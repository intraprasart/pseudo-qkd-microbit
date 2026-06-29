#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pseudo-QKD Demonstrator — Windows 7 compatible server (USB serial edition).

Why a separate version?
  Bluetooth (the `bleak` library) only works on Windows 10+, so on Windows 7 the
  micro:bits must be connected by **USB cable** and talk over **serial** instead.
  This build therefore uses only the Python standard library + `pyserial` (no
  FastAPI / uvicorn / pydantic / bleak), so it installs and runs on the last
  Windows-7-compatible Python (3.8). The browser dashboard uses simple polling
  instead of WebSockets.

Wire protocol over serial (newline-terminated, same as the BLE edition):
  server -> ALICE : WHO | PREP <r> | PEER <r> <bobBasis>
  ALICE  -> server: HELLO ALICE | BIT <r> <bit> <R|X> | SIFT <r> <KEEP|DROP> <bit>
  server -> BOB   : WHO | MEAS <r> | RECV <r> <bit> | PEER <r> <aliceBasis>
  BOB    -> server: HELLO BOB | BASIS <r> <R|X> | SIFT <r> <KEEP|DROP> <bit>
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import random
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
MICROBIT_VID = 0x0D28          # ARM mbed USB vendor id used by the micro:bit
BAUD = 115200
HOST = "127.0.0.1"
PORT = int(os.environ.get("PQK_PORT", "8000"))
WEB_DIR = Path(__file__).resolve().parent / "web"
BASES = ("R", "X")
RESPONSE_TIMEOUT = 12.0         # generous: the firmware pauses ~2 s per gate


# --------------------------------------------------------------------------- #
# PQC hybrid key engine (educational, self-contained)
# --------------------------------------------------------------------------- #
def _bits_to_bytes(bits):
    out = bytearray()
    for i in range(0, len(bits), 8):
        chunk = bits[i:i + 8]
        byte = 0
        for b in chunk:
            byte = (byte << 1) | (b & 1)
        byte <<= (8 - len(chunk))
        out.append(byte)
    return bytes(out)


def _keystream(key, length):
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hashlib.sha256(key + counter.to_bytes(4, "big")).digest())
        counter += 1
    return bytes(out[:length])


def derive_hybrid_key(sifted_bits, session_id, qber):
    pseudo_qkd_key = _bits_to_bytes(sifted_bits)
    pqc_secret = os.urandom(32)
    material = pseudo_qkd_key + pqc_secret + session_id.encode() + ("%.4f" % qber).encode()
    final_key = hashlib.sha256(material).digest()
    plaintext = "QUANTUM SAFE"
    ks = _keystream(final_key, len(plaintext))
    ct = bytes(a ^ b for a, b in zip(plaintext.encode(), ks))
    return {
        "pseudo_qkd_key_hex": pseudo_qkd_key.hex(),
        "pqc_secret_hex": pqc_secret.hex(),
        "final_key_hex": final_key.hex(),
        "demo_plaintext": plaintext,
        "demo_ciphertext_hex": ct.hex(),
    }


# --------------------------------------------------------------------------- #
# Channel (the "physics" — server relays the qubit in v1)
# --------------------------------------------------------------------------- #
class ServerRelayChannel:
    def __init__(self, noise=0.0, eve_enabled=False, seed=None):
        self.noise = noise
        self.eve_enabled = eve_enabled
        self.rng = random.Random(seed)

    def _measure(self, bit, prep_basis, meas_basis):
        if prep_basis == meas_basis:
            return bit
        return self.rng.randint(0, 1)

    def transmit(self, alice_bit, alice_basis, bob_basis):
        bit_in_flight, basis_in_flight = alice_bit, alice_basis
        eve_intercepted = False
        eve_basis = None
        if self.eve_enabled:
            eve_intercepted = True
            eve_basis = self.rng.choice(BASES)
            bit_in_flight = self._measure(alice_bit, alice_basis, eve_basis)
            basis_in_flight = eve_basis
        bob_bit = self._measure(bit_in_flight, basis_in_flight, bob_basis)
        noise_flip = False
        if self.noise > 0 and self.rng.random() < self.noise:
            bob_bit ^= 1
            noise_flip = True
        return {
            "bob_bit": bob_bit,
            "eve_intercepted": eve_intercepted,
            "eve_basis": eve_basis,
            "noise_flip": noise_flip,
        }


# --------------------------------------------------------------------------- #
# One micro:bit over a serial port
# --------------------------------------------------------------------------- #
class BoardLink:
    def __init__(self, ser, addr, hub):
        self.ser = ser
        self.addr = addr
        self.hub = hub
        self.role = None
        self.q = queue.Queue()
        self._stop = False
        self._buf = b""
        self._t = threading.Thread(target=self._reader, daemon=True)
        self._t.start()

    def _reader(self):
        while not self._stop:
            try:
                data = self.ser.read(64)
            except Exception:
                break
            if not data:
                continue
            self._buf += data
            while b"\n" in self._buf:
                raw, self._buf = self._buf.split(b"\n", 1)
                line = raw.decode("utf-8", "ignore").strip()
                if not line:
                    continue
                self._dispatch(line)

    def _dispatch(self, line):
        if line.startswith("HELLO ") and self.role is None:
            role = line.split(" ", 1)[1].strip().upper()
            if role in ("ALICE", "BOB"):
                self.role = role
                self.hub.on_identified(role, self)
            return
        self.hub.add_log("%s %s" % (self.role or self.addr, line))
        if self.role:
            self.q.put(line)

    def send(self, line):
        try:
            self.ser.write((line + "\n").encode("utf-8"))
            self.hub.add_log(">> %s %s" % (self.role or self.addr, line))
        except Exception as exc:
            self.hub.add_log("!! write failed %s: %s" % (self.addr, exc))

    def read_line(self, prefix, timeout):
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                return None
            try:
                line = self.q.get(timeout=remaining)
            except queue.Empty:
                return None
            if line.startswith(prefix):
                return line

    def close(self):
        self._stop = True
        try:
            self.ser.close()
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Hub: holds all state + runs the protocol
# --------------------------------------------------------------------------- #
class Hub:
    def __init__(self):
        self.lock = threading.Lock()
        self.connections = {"ALICE": False, "BOB": False}
        self.links = {}                       # role -> BoardLink
        self._all_links = []                  # every opened link (pre-identify)
        self.running = False
        self.mode = "serial-win7"
        self.status = "Server started. Plug in both micro:bits, then click Connect."
        self.rounds = []
        self.summary = None
        self.log = []
        self.session_state = {"status": "idle", "progress": {"done": 0, "total": 0}}
        self._step = threading.Event()
        self._abort = False
        self._connecting = False

    # ---- helpers -------------------------------------------------------- #
    def add_log(self, msg):
        with self.lock:
            self.log.append(msg)
            if len(self.log) > 400:
                self.log = self.log[-400:]

    def set_status(self, msg):
        with self.lock:
            self.status = msg

    def on_identified(self, role, link):
        with self.lock:
            if role not in self.links:
                self.links[role] = link
                self.connections[role] = True
                self.status = "%s connected." % role

    def both_ready(self):
        with self.lock:
            return all(self.connections.values())

    def state(self):
        with self.lock:
            return {
                "mode": self.mode,
                "connections": dict(self.connections),
                "running": self.running,
                "status": self.status,
                "session_state": dict(self.session_state),
                "rounds": list(self.rounds),
                "summary": self.summary,
                "log": list(self.log[-120:]),
            }

    # ---- connect (scan + identify over serial) -------------------------- #
    def connect(self):
        if self._connecting or self.both_ready():
            return
        self._connecting = True
        try:
            if serial is None:
                self.set_status("pyserial is not installed. Run the launcher again.")
                return
            ports = []
            for p in list_ports.comports():
                desc = (p.description or "").lower()
                if p.vid == MICROBIT_VID or "mbed" in desc or "micro:bit" in desc:
                    ports.append(p.device)
            if not ports:
                self.set_status("No micro:bit found on USB. Plug both boards in with "
                                "USB cables (they should show A / B), then click Connect.")
                return
            self.set_status("Opening %d serial port(s)..." % len(ports))
            for dev in ports:
                try:
                    ser = serial.Serial(dev, BAUD, timeout=0.2)
                except Exception as exc:
                    self.add_log("!! cannot open %s: %s" % (dev, exc))
                    continue
                self._all_links.append(BoardLink(ser, dev, self))
            # ask every board who it is
            time.sleep(0.3)
            for _ in range(3):
                if self.both_ready():
                    break
                for link in self._all_links:
                    link.send("WHO")
                t_end = time.time() + 2.0
                while time.time() < t_end and not self.both_ready():
                    time.sleep(0.1)
            if not self.both_ready():
                got = [r for r, ok in self.connections.items() if ok]
                self.set_status("Identified %s of 2 boards. Make sure BOTH are plugged "
                                "in and flashed with the serial Alice/Bob firmware." % len(got))
            else:
                self.set_status("Alice and Bob connected. Click Start.")
        finally:
            self._connecting = False

    # ---- session -------------------------------------------------------- #
    def start_session(self, params):
        if self.running:
            return False, "A session is already running."
        if not self.both_ready():
            return False, "Connect both micro:bits first."
        self._abort = False
        self.running = True
        threading.Thread(target=self._run_session, args=(params,), daemon=True).start()
        return True, None

    def step(self):
        self._step.set()

    def stop(self):
        self._abort = True
        self._step.set()

    def _run_session(self, params):
        rounds = max(1, min(int(params.get("rounds", 16)), 256))
        noise = min(max(float(params.get("noise", 0.02)), 0.0), 1.0)
        eve = bool(params.get("eve_enabled", False))
        mode = "step" if params.get("mode") == "step" else "auto"
        delay = min(max(float(params.get("auto_delay_s", 0.6)), 0.0), 5.0)
        qber_alarm = 0.11
        session_id = os.urandom(6).hex()
        channel = ServerRelayChannel(noise=noise, eve_enabled=eve)

        with self.lock:
            self.rounds = []
            self.summary = None
            self.session_state = {"status": "running", "progress": {"done": 0, "total": rounds}}
        try:
            records = []
            for r in range(1, rounds + 1):
                if self._abort:
                    break
                rec = self._one_round(r, channel)
                if rec is None:
                    self.set_status("No response from a micro:bit on round %d." % r)
                    with self.lock:
                        self.session_state = {"status": "error",
                                              "progress": {"done": len(records), "total": rounds}}
                    return
                records.append(rec)
                with self.lock:
                    self.rounds.append(rec)
                    self.session_state = {"status": "running",
                                          "progress": {"done": r, "total": rounds}}
                if mode == "step":
                    if r < rounds:
                        self._step.clear()
                        self._step.wait()
                else:
                    time.sleep(delay)

            kept = [x for x in records if x["kept"]]
            errors = sum(1 for x in kept if x["error"])
            qber = (errors / len(kept)) if kept else 0.0
            sifted = [x["alice_bit"] for x in kept]
            summary = {
                "session_id": session_id,
                "raw_pulses": len(records),
                "kept_bits": len(kept),
                "discarded_bits": len(records) - len(kept),
                "key_length": len(sifted),
                "qber": round(qber, 4),
                "eve_enabled": eve,
                "eve_detected": qber > qber_alarm,
                "hybrid_key": derive_hybrid_key(sifted, session_id, qber),
            }
            with self.lock:
                self.summary = summary
                self.session_state = {"status": "aborted" if self._abort else "complete",
                                      "progress": {"done": len(records), "total": rounds}}
        finally:
            self.running = False

    def _one_round(self, r, channel):
        a = self.links.get("ALICE")
        b = self.links.get("BOB")
        if not a or not b:
            return None
        a.send("PREP %d" % r)
        line = a.read_line("BIT", RESPONSE_TIMEOUT)
        if not line:
            return None
        _, _r, abit_s, abasis = line.split()
        alice_bit, alice_basis = int(abit_s), abasis.upper()

        b.send("MEAS %d" % r)
        line = b.read_line("BASIS", RESPONSE_TIMEOUT)
        if not line:
            return None
        _, _r, bbasis = line.split()
        bob_basis = bbasis.upper()

        result = channel.transmit(alice_bit, alice_basis, bob_basis)
        b.send("RECV %d %d" % (r, result["bob_bit"]))
        a.send("PEER %d %s" % (r, bob_basis))
        b.send("PEER %d %s" % (r, alice_basis))

        la = a.read_line("SIFT", RESPONSE_TIMEOUT)
        lb = b.read_line("SIFT", RESPONSE_TIMEOUT)
        if not la or not lb:
            return None
        _, _r, a_dec, a_bit = la.split()
        _, _r, b_dec, b_bit = lb.split()
        alice_keep = a_dec.upper() == "KEEP"
        bob_keep = b_dec.upper() == "KEEP"
        alice_bit, bob_bit = int(a_bit), int(b_bit)
        kept = alice_keep and bob_keep
        return {
            "round": r,
            "alice_bit": alice_bit,
            "alice_basis": alice_basis,
            "bob_basis": bob_basis,
            "bob_bit": bob_bit,
            "basis_match": alice_basis == bob_basis,
            "kept": kept,
            "error": kept and (bob_bit != alice_bit),
            "alice_keep": alice_keep,
            "bob_keep": bob_keep,
            "decisions_agree": alice_keep == bob_keep,
            "eve_intercepted": result["eve_intercepted"],
            "eve_basis": result["eve_basis"],
            "noise_flip": result["noise_flip"],
        }


HUB = Hub()


# --------------------------------------------------------------------------- #
# HTTP server (stdlib)
# --------------------------------------------------------------------------- #
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # quiet

    def _send(self, body, ctype="application/json", code=200):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _file(self, path, ctype):
        try:
            self._send(path.read_bytes(), ctype)
        except Exception:
            self._send("not found", "text/plain", 404)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index"):
            self._file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        elif self.path.startswith("/static/"):
            name = self.path.split("?")[0][len("/static/"):]
            ext = name.rsplit(".", 1)[-1].lower()
            ctype = {"js": "application/javascript", "css": "text/css",
                     "html": "text/html"}.get(ext, "text/plain")
            self._file(WEB_DIR / name, ctype + "; charset=utf-8")
        elif self.path.startswith("/api/state"):
            self._send(HUB.state())
        else:
            self._send("not found", "text/plain", 404)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(n) if n else b""
            return json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            return {}

    def do_POST(self):
        if self.path.startswith("/api/connect"):
            threading.Thread(target=HUB.connect, daemon=True).start()
            self._send({"ok": True})
        elif self.path.startswith("/api/session/start"):
            ok, err = HUB.start_session(self._body())
            self._send({"ok": ok, "error": err}, code=200 if ok else 409)
        elif self.path.startswith("/api/session/step"):
            HUB.step()
            self._send({"ok": True})
        elif self.path.startswith("/api/session/stop"):
            HUB.stop()
            self._send({"ok": True})
        else:
            self._send("not found", "text/plain", 404)


def main():
    print("=" * 55)
    print("  Pseudo-QKD Demonstrator  (Windows 7 / USB serial)")
    print("  open  http://%s:%d" % (HOST, PORT))
    print("  Ctrl-C to stop")
    print("=" * 55)
    if serial is None:
        print("WARNING: pyserial not installed -> 'pip install pyserial'")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    try:
        webbrowser.open("http://%s:%d" % (HOST, PORT))
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
