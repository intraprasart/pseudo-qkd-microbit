"""Bluetooth Low Energy link to the Alice and Bob micro:bits.

The protocol engine only ever talks to the abstract :class:`BLEManager`
interface, so the same engine drives:

* :class:`RealBLEManager` - connects to two physical micro:bits over BLE
  (Nordic UART Service) using ``bleak``.
* :class:`MockBLEManager` - fakes both boards in software so the whole
  system (server + dashboard) can be demoed with no hardware.

Wire protocol (newline-terminated ASCII strings, both directions):

    server -> ALICE : "PREP <round>"
    ALICE  -> server: "HELLO ALICE"      (once, on connect)
                      "BIT <round> <bit> <R|X>"
    server -> BOB   : "MEAS <round>"
                      "SHOW <round> <bit>"
    BOB    -> server: "HELLO BOB"         (once, on connect)
                      "BASIS <round> <R|X>"
"""
from __future__ import annotations

import asyncio
import random
from typing import Optional

from . import config
from .events import EventBus

ALICE = "ALICE"
BOB = "BOB"
ROLES = (ALICE, BOB)


class BLEManager:
    """Shared behaviour for real and mock links."""

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self.connected: dict[str, bool] = {ALICE: False, BOB: False}
        self._queues: dict[str, asyncio.Queue] = {r: asyncio.Queue() for r in ROLES}

    # -- lifecycle ---------------------------------------------------------
    async def start(self) -> None:           # pragma: no cover - overridden
        raise NotImplementedError

    async def stop(self) -> None:
        pass

    # -- io ----------------------------------------------------------------
    async def send(self, role: str, line: str) -> None:  # pragma: no cover
        raise NotImplementedError

    async def read_line(self, role: str, timeout: float) -> Optional[str]:
        """Return the next line from *role*, or ``None`` on timeout."""
        try:
            return await asyncio.wait_for(self._queues[role].get(), timeout)
        except asyncio.TimeoutError:
            return None

    async def await_response(self, role: str, prefix: str, timeout: float) -> Optional[str]:
        """Read lines from *role* until one starts with *prefix*."""
        loop = asyncio.get_event_loop()
        deadline = loop.time() + timeout
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                return None
            line = await self.read_line(role, remaining)
            if line is None:
                return None
            if line.startswith(prefix):
                return line
            # Anything else (e.g. a stray HELLO) is surfaced for debugging.
            await self.bus.publish("ble_line", {"role": role, "line": line})

    # -- helpers for subclasses -------------------------------------------
    async def _deliver(self, role: str, line: str) -> None:
        line = line.strip()
        if not line:
            return
        if line == f"HELLO {role}":
            await self._mark_connected(role)
            return
        await self.bus.publish("ble_line", {"role": role, "line": line})
        await self._queues[role].put(line)

    async def _mark_connected(self, role: str) -> None:
        self.connected[role] = True
        await self.bus.publish("connections", dict(self.connected))

    async def _mark_disconnected(self, role: str) -> None:
        self.connected[role] = False
        await self.bus.publish("connections", dict(self.connected))

    def both_ready(self) -> bool:
        return all(self.connected.values())


class MockBLEManager(BLEManager):
    """Simulates two micro:bits running the Alice/Bob firmware.

    Mirrors the on-device logic: each "board" keeps its own per-round state and
    makes its own keep/drop decision when it receives the peer's basis.
    """

    def __init__(self, bus: EventBus, seed: Optional[int] = None,
                 pace: Optional[float] = None) -> None:
        super().__init__(bus)
        self._rng = random.Random(seed)
        # Seconds the fake boards linger (mirrors the 2s gate display on real
        # hardware) so the dashboard cadence is the same with or without boards.
        self._pace = config.MOCK_PACE_S if pace is None else pace
        # Per-round memory, exactly like the variables a micro:bit would hold.
        self._a_bit: dict[str, int] = {}
        self._a_basis: dict[str, str] = {}
        self._b_basis: dict[str, str] = {}
        self._b_bit: dict[str, int] = {}

    async def start(self) -> None:
        await self.bus.publish(
            "status", {"mode": "mock", "message": "Mock micro:bits ready (no hardware)."}
        )
        # Both "boards" announce themselves just like the real firmware does.
        await asyncio.sleep(0.2)
        await self._mark_connected(ALICE)
        await asyncio.sleep(0.1)
        await self._mark_connected(BOB)

    async def send(self, role: str, line: str) -> None:
        await self.bus.publish("ble_line", {"role": role, "line": f">> {line}"})
        parts = line.split()
        cmd = parts[0]

        if role == ALICE:
            if cmd == "PREP":
                r = parts[1]
                self._a_bit[r] = self._rng.randint(0, 1)
                self._a_basis[r] = self._rng.choice(config.BASES)
                await asyncio.sleep(self._pace)         # gate shown ~2s, then bit
                await self._deliver(ALICE, f"BIT {r} {self._a_bit[r]} {self._a_basis[r]}")
            elif cmd == "PEER":            # Bob's basis arrives -> Alice sifts
                r, peer_basis = parts[1], parts[2]
                keep = peer_basis.upper() == self._a_basis.get(r)
                decision = "KEEP" if keep else "DROP"
                await asyncio.sleep(self._pace * 0.6)    # keep/drop verdict shown
                await self._deliver(ALICE, f"SIFT {r} {decision} {self._a_bit.get(r, 0)}")

        elif role == BOB:
            if cmd == "MEAS":
                r = parts[1]
                self._b_basis[r] = self._rng.choice(config.BASES)
                await asyncio.sleep(self._pace)          # gate shown ~2s
                await self._deliver(BOB, f"BASIS {r} {self._b_basis[r]}")
            elif cmd == "RECV":            # the bit Bob measured (no reply)
                r = parts[1]
                self._b_bit[r] = int(parts[2])
                await asyncio.sleep(self._pace * 0.75)    # received bit shown
            elif cmd == "PEER":            # Alice's basis arrives -> Bob sifts
                r, peer_basis = parts[1], parts[2]
                keep = peer_basis.upper() == self._b_basis.get(r)
                decision = "KEEP" if keep else "DROP"
                await asyncio.sleep(self._pace * 0.6)     # keep/drop verdict shown
                await self._deliver(BOB, f"SIFT {r} {decision} {self._b_bit.get(r, 0)}")


class RealBLEManager(BLEManager):
    """Connects to two physical micro:bits over the Nordic UART Service."""

    def __init__(self, bus: EventBus) -> None:
        super().__init__(bus)
        self._clients: dict[str, object] = {}
        self._buffers: dict[str, str] = {ALICE: "", BOB: ""}

    async def start(self) -> None:
        try:
            from bleak import BleakClient, BleakScanner
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "bleak is not installed. Run 'pip install bleak' or start in mock "
                "mode (PQK_MODE=mock)."
            ) from exc

        await self.bus.publish(
            "status", {"mode": "ble", "message": "Scanning for micro:bits..."}
        )
        found = await BleakScanner.discover(timeout=config.SCAN_TIMEOUT_S, return_adv=True)

        # Tier 1: devices we can identify from the advertisement (name or UART UUID).
        # Tier 2 (macOS): unnamed devices that are physically close (strong RSSI) —
        # we will connect-probe these and keep only the ones exposing the UART
        # service and greeting us with HELLO.
        fast: list = []
        maybe: list = []
        for dev, adv in found.values():
            name = (dev.name or getattr(adv, "local_name", None) or "")
            uuids = [str(u).lower() for u in (getattr(adv, "service_uuids", None) or [])]
            rssi = getattr(adv, "rssi", None)
            if config.MICROBIT_NAME_HINT in name.lower() or any(u.startswith("6e400001") for u in uuids):
                fast.append(dev)
            elif not name and rssi is not None and rssi >= config.PROBE_RSSI_MIN:
                maybe.append((rssi, dev))

        maybe.sort(key=lambda x: x[0], reverse=True)   # closest first
        ordered = fast + [d for _, d in maybe[:config.PROBE_MAX]]
        if not ordered:
            raise RuntimeError(
                "No micro:bit found. Boards show A/B but aren't reachable. Check: "
                "(1) 'No Pairing Required' is set in MakeCode Project Settings, "
                "(2) place the boards right next to the computer, then try again."
            )

        await self.bus.publish(
            "status",
            {"mode": "ble",
             "message": f"Identifying micro:bits ({len(fast)} by name, probing "
                        f"{min(len(maybe), config.PROBE_MAX)} nearby devices)..."},
        )

        for i, device in enumerate(ordered, 1):
            if self.both_ready():
                break
            await self.bus.publish(
                "status", {"mode": "ble", "message": f"Trying device {i}/{len(ordered)}..."}
            )
            await self._try_board(device)

        if not self.both_ready():
            got = [r for r, ok in self.connected.items() if ok]
            raise RuntimeError(
                f"Identified {len(got)} of 2 boards {got or ''}. "
                "Make sure BOTH boards show A/B, have 'No Pairing Required' set, and "
                "are right next to the computer, then click Connect again."
            )
        await self.bus.publish(
            "status", {"mode": "ble", "message": "Alice and Bob connected."}
        )

    async def _try_board(self, device) -> None:
        """Connect to one candidate and verify it's our board (UART + HELLO).

        Retries once (bleak/macOS often fails the first attempt) and logs the real
        error + what was discovered, so failures are actually diagnosable.
        """
        from bleak import BleakClient

        addr = str(device.address)

        async def note(msg: str) -> None:
            await self.bus.publish("ble_line", {"role": "?", "line": f"{addr}: {msg}"})

        def make_handler(client):
            role_box: dict[str, Optional[str]] = {"role": None}

            def handler(_char, data: bytearray) -> None:
                text = data.decode(errors="ignore")
                buf_key = role_box["role"] or addr
                self._buffers[buf_key] = self._buffers.get(buf_key, "") + text
                while "\n" in self._buffers[buf_key]:
                    line, self._buffers[buf_key] = self._buffers[buf_key].split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("HELLO ") and role_box["role"] is None:
                        role = line.split(" ", 1)[1].strip().upper()
                        if role in ROLES and role not in self._clients:
                            role_box["role"] = role
                            self._clients[role] = client
                            self._buffers[role] = self._buffers.get(role, "") + self._buffers.pop(addr, "")
                            asyncio.create_task(self._mark_connected(role))
                        continue
                    target = role_box["role"]
                    if target:
                        asyncio.create_task(self._deliver(target, line))
            return handler, role_box

        for attempt in (1, 2):
            client = BleakClient(device)
            try:
                await asyncio.wait_for(client.connect(), timeout=config.CONNECT_TIMEOUT_S)
            except Exception as exc:  # noqa: BLE001
                await note(f"connect attempt {attempt} failed: {exc}")
                continue

            await asyncio.sleep(0.6)  # let the link settle / discovery finish

            # Locate the UART characteristics by object (more reliable than by UUID).
            try:
                services = list(client.services)
            except Exception:
                services = []
            tx = rx = None
            for s in services:
                for c in s.characteristics:
                    cu = str(c.uuid).lower()
                    if cu.startswith("6e400003"):
                        tx = c
                    elif cu.startswith("6e400002"):
                        rx = c
            await note(f"connected (try {attempt}): {len(services)} services, "
                       f"UART tx={'ok' if tx else 'MISSING'} rx={'ok' if rx else 'MISSING'}")

            # Definitely a different device (services found, no UART) -> give up on it.
            if services and tx is None and not any(
                str(s.uuid).lower().startswith("6e400001") for s in services
            ):
                await client.disconnect()
                return
            if tx is None:
                if attempt == 1:
                    await note("UART characteristic not found — retrying")
                else:
                    # Dump what WAS discovered so we can see the real UUIDs.
                    char_uuids = [str(c.uuid)[:8] for s in services for c in s.characteristics]
                    await note("UART tx char never appeared. discovered chars: "
                               + (", ".join(char_uuids) if char_uuids else "none"))
                try:
                    await client.disconnect()
                except Exception:
                    pass
                continue

            handler, role_box = make_handler(client)
            try:
                await client.start_notify(tx, handler)
            except Exception as exc:  # noqa: BLE001
                await note(f"subscribe failed: {exc}")
                try:
                    await client.disconnect()
                except Exception:
                    pass
                continue

            # Subscribed — ask the board to identify itself.
            for _ in range(3):
                if role_box["role"] is not None:
                    break
                if not client.is_connected:
                    await note("disconnected during handshake")
                    break
                try:
                    target_rx = rx if rx is not None else config.NUS_RX_CHAR
                    await client.write_gatt_char(target_rx, b"WHO\n", response=False)
                except Exception as exc:  # noqa: BLE001
                    await note(f"WHO write failed: {exc}")
                    break
                for _ in range(20):             # wait ~2 s for the reply
                    if role_box["role"] is not None:
                        break
                    await asyncio.sleep(0.1)

            if role_box["role"] is not None:
                return  # success

            await note("connected + subscribed but no HELLO (firmware must reply to WHO)")
            try:
                await client.disconnect()
            except Exception:
                pass
            return  # connected fine; retrying won't help a firmware issue

    async def send(self, role: str, line: str) -> None:
        client = self._clients.get(role)
        if client is None:
            await self.bus.publish(
                "ble_line", {"role": role, "line": f"!! not connected: {line}"}
            )
            return
        await self.bus.publish("ble_line", {"role": role, "line": f">> {line}"})
        await client.write_gatt_char(config.NUS_RX_CHAR, (line + "\n").encode(), response=False)

    async def stop(self) -> None:
        for client in self._clients.values():
            try:
                await client.disconnect()
            except Exception:
                pass
        self._clients.clear()


def make_ble_manager(bus: EventBus) -> BLEManager:
    if config.RUN_MODE == "ble":
        return RealBLEManager(bus)
    return MockBLEManager(bus)
