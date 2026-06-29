"""Central configuration for the Pseudo-QKD demonstration server.

Everything that might need tuning (BLE UUIDs, timeouts, default protocol
parameters) lives here so the rest of the code stays declarative.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

# --- Nordic UART Service (the service the micro:bit Bluetooth UART exposes) ---
# These UUIDs are fixed by the micro:bit firmware / Nordic spec.
NUS_SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_RX_CHAR = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # write TO the micro:bit
NUS_TX_CHAR = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # notify FROM the micro:bit

# A device is considered a micro:bit if its advertised name contains this.
MICROBIT_NAME_HINT = "micro:bit"

# How the server reaches the boards. "mock" needs no hardware at all.
RUN_MODE = os.environ.get("PQK_MODE", "mock").lower()  # "mock" | "ble"

# BLE scan / connect timing.
SCAN_TIMEOUT_S = float(os.environ.get("PQK_SCAN_TIMEOUT", "12"))
RESPONSE_TIMEOUT_S = float(os.environ.get("PQK_RESPONSE_TIMEOUT", "12"))
CONNECT_TIMEOUT_S = float(os.environ.get("PQK_CONNECT_TIMEOUT", "8"))

# macOS hides the micro:bit name and the boards don't advertise the UART service,
# so when name/UUID matching fails we connect-probe the closest unnamed devices
# and check their GATT for the Nordic UART Service. Bring the boards near the Mac.
PROBE_RSSI_MIN = float(os.environ.get("PQK_PROBE_RSSI", "-75"))  # only "close" devices
PROBE_MAX = int(os.environ.get("PQK_PROBE_MAX", "8"))            # cap probes for speed

# Demo pacing for MOCK mode: how long the fake boards linger so the dashboard
# cadence matches the 2-second gate display on the real micro:bits.
# Set PQK_MOCK_PACE=0 for fast automated tests.
MOCK_PACE_S = float(os.environ.get("PQK_MOCK_PACE", "2.0"))

# HTTP server.
HOST = os.environ.get("PQK_HOST", "127.0.0.1")
PORT = int(os.environ.get("PQK_PORT", "8000"))


@dataclass
class SessionParams:
    """Tunable parameters for a single Pseudo-QKD run."""

    rounds: int = 16
    noise: float = 0.02          # probability the channel flips a matched bit
    eve_enabled: bool = False    # intercept-resend eavesdropper
    mode: str = "auto"           # "auto" (timed) | "step" (wait for operator)
    auto_delay_s: float = 0.6    # pause between rounds in auto mode
    # Above this sifted-key error rate, the channel is flagged compromised.
    qber_alarm: float = 0.11

    def sanitised(self) -> "SessionParams":
        return SessionParams(
            rounds=max(1, min(int(self.rounds), 256)),
            noise=float(min(max(self.noise, 0.0), 1.0)),
            eve_enabled=bool(self.eve_enabled),
            mode="step" if self.mode == "step" else "auto",
            auto_delay_s=float(min(max(self.auto_delay_s, 0.0), 5.0)),
            qber_alarm=float(min(max(self.qber_alarm, 0.0), 1.0)),
        )


# Basis encoding shared across the whole system.
#   R = rectilinear (+)   X = diagonal (x)
BASES = ("R", "X")
