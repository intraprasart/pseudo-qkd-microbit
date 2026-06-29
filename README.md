# Pseudo-QKD micro:bit Demonstrator

An educational **hardware-in-the-loop** demonstrator for quantum-safe key
establishment. Two **micro:bit** boards act as **Alice** and **Bob**; a Python
**server** sits in the middle, relays the BB84-style protocol over **Bluetooth**,
and streams every step live to a **browser dashboard**.

> ⚠️ This is a *QKD-inspired educational* system. The optical/quantum channel is
> simulated by the server (v1). It demonstrates the concepts — bit/basis
> preparation, measurement, sifting, QBER, eavesdropping, and PQC hybrid keys —
> not real quantum security.

## Architecture

```
 micro:bit ALICE ─┐                            ┌─ browser dashboard
   (Bluetooth)    │                            │     (WebSocket)
                  ▼                            ▲
            ┌───────────────── SERVER ─────────────────┐
            │  BLE link · channel · protocol · PQC KDF  │
            └───────────────────────────────────────────┘
                  ▲
   (Bluetooth)    │
 micro:bit BOB ───┘
```

The **channel** is an abstraction (`server/channel.py`): today it's
`ServerRelayChannel` (server is the intermediary, with noise + optional Eve);
later it can be swapped for an **external light-sensor** channel without touching
the protocol engine.

## Easiest start: double-click

For a one-click demo (runs the server in **real micro:bit mode** and opens the
dashboard in your browser automatically):

- **macOS** — double-click [`Start_PseudoQKD.command`](Start_PseudoQKD.command)
- **Windows** — double-click [`Start_PseudoQKD.bat`](Start_PseudoQKD.bat)

On first run the launcher creates a self-contained virtual environment
(`.venv/`) in this folder and installs the Python libraries into it (so it never
clashes with other Python installs on the machine — this was the cause of a
"Terminal opens but nothing happens" issue). It then starts the server, waits
until it is ready, and opens <http://127.0.0.1:8000>. Close the window (or press
Ctrl-C) to stop. Then click **Connect micro:bits** → **Start**.

The Terminal window that stays open showing log lines *is* the running server —
leave it open while you use the demo. If the browser does not pop up by itself,
Cmd-click (macOS) the `http://127.0.0.1:8000` link in the Terminal.

> macOS first run: if double-click is blocked ("unidentified developer"),
> right-click the file → **Open** → **Open** (once). The first BLE run also asks
> for **Bluetooth permission** — allow it.

### Windows 7 (or no Bluetooth)? Use the USB serial edition

Bluetooth (`bleak`) needs Windows 10+. For **Windows 7**, or any machine where
you'd rather connect the boards by **USB cable**, use the separate self-contained
build in [`windows7/`](windows7/) — stdlib + `pyserial` only, serial firmware,
double-click `Start_Server_Win7.bat`. See [`windows7/README.md`](windows7/README.md).

## Quick start (no hardware needed)

```bash
pip install -r requirements.txt
python run.py                 # mock mode: fakes both micro:bits
# open http://127.0.0.1:8000  → Connect → Start
```

## With two real micro:bits

1. Flash the boards — see [`firmware/README.md`](firmware/README.md).
2. `pip install bleak`
3. `python run.py --ble`
4. Open <http://127.0.0.1:8000>, click **Connect micro:bits**, then **Start**.

> macOS: the first BLE run will ask for **Bluetooth permission** for your
> terminal/Python — allow it.

## Try this

- **Baseline:** noise ≈ 2%, Eve off → low QBER, key accepted.
- **Eavesdropper:** turn **Eve** on → QBER jumps toward ~25%, channel flagged
  compromised. That's the whole point of QKD.
- **Step mode:** set pacing to *Step* and click **Next ▸** to walk through one bit
  at a time for teaching.

## Project layout

```
server/   FastAPI app, BLE manager, channel, protocol engine, PQC KDF
web/      browser dashboard (vanilla JS + WebSocket)
firmware/ MakeCode JavaScript for the Alice & Bob micro:bits
docs/     architecture notes
run.py    launcher (--ble for real hardware)
```

See [`docs/architecture.md`](docs/architecture.md) for the design and the
wire protocol.
