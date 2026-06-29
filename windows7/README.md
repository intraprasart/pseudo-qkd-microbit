# Pseudo-QKD Demonstrator — Windows 7 edition (USB serial)

A **separate, self-contained** build of the server that runs on **Windows 7**
(and any other computer). It connects to the micro:bits over a **USB cable**
(serial) instead of Bluetooth, and uses only the Python standard library +
`pyserial` — no FastAPI/uvicorn/bleak.

## Why a different version?

The main build talks to the boards over **Bluetooth** using `bleak`, which on
Windows requires the WinRT BLE API — that exists only on **Windows 10+**. There
is no general BLE support on Windows 7, so this edition uses **USB serial**
instead. Bonus: it's wired, so there are no Bluetooth pairing / discovery issues
at all — it's more reliable for a live demo.

| | Main build | This Win7 build |
|--|-----------|-----------------|
| Link | Bluetooth (wireless) | USB cable (serial) |
| Needs | Windows 10+/macOS/Linux, `bleak` | Windows 7+, `pyserial` only |
| Web | FastAPI + WebSocket | stdlib `http.server` + polling |
| Firmware | Bluetooth UART (`firmware/`) | Serial (`firmware/*_serial.js`) |

## Requirements

- **Python 3.8** on Windows 7 (the last CPython that supports Win7) —
  <https://www.python.org/downloads/release/python-3810/> (tick *Add Python to PATH*).
  On Windows 10/11 any modern Python works too.
- 2 × micro:bit + 2 × USB cables.
- On Windows 7 you may need the **mbed serial driver** so the micro:bit shows up
  as a COM port: <https://os.mbed.com/handbook/Windows-serial-configuration>
  (micro:bit V2 usually works without it; V1 often needs it).

## Steps

1. **Flash the serial firmware** (this build, not the Bluetooth one):
   - Open <https://makecode.microbit.org>, paste `firmware/alice_serial.js` into
     one project and `firmware/bob_serial.js` into another, then download each to
     a board over USB. *(No Bluetooth extension, no pairing settings needed.)*
   - Each board shows its letter **A** / **B** when running.
2. **Plug both micro:bits into the PC** with USB cables.
3. **Double-click `Start_Server_Win7.bat`.** First run creates `.venv` and
   installs `pyserial`; then the browser opens at <http://127.0.0.1:8000>.
4. Click **Connect micro:bits (USB)** → each board shows ✓ → then **Start**.

## How it identifies the boards

The server scans COM ports for the micro:bit USB vendor id (0x0D28), opens each,
sends `WHO`, and reads back `HELLO ALICE` / `HELLO BOB` — so it doesn't matter
which board is on which COM port.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| "No micro:bit found on USB" | Plug boards in; install the mbed serial driver (Win7); check they show A/B |
| COM port won't open | Close MakeCode / any app using the port (Device Manager → Ports shows the COM number) |
| `pyserial` install fails | Needs internet on first run; corporate proxies may block PyPI |
| Browser didn't open | Go to <http://127.0.0.1:8000> manually |

## Files

```
windows7/
├── server_win7.py        self-contained server (stdlib + pyserial)
├── Start_Server_Win7.bat double-click launcher
├── requirements_win7.txt pyserial
├── web/                  polling dashboard (index.html, app.js, style.css)
└── firmware/             alice_serial.js, bob_serial.js
```
