#!/usr/bin/env python3
"""Launcher for the Pseudo-QKD micro:bit demonstration server.

Usage:
    python run.py            # mock mode (no hardware) - great for the dashboard
    python run.py --ble      # connect to two real micro:bits over Bluetooth
    python run.py --ble --port 9000

Then open http://127.0.0.1:8000 in a browser.
"""
from __future__ import annotations

import argparse
import os


def main() -> None:
    parser = argparse.ArgumentParser(description="Pseudo-QKD micro:bit server")
    parser.add_argument("--ble", action="store_true",
                        help="use real micro:bits over Bluetooth (default: mock)")
    parser.add_argument("--host", default=os.environ.get("PQK_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PQK_PORT", "8000")))
    args = parser.parse_args()

    os.environ["PQK_MODE"] = "ble" if args.ble else "mock"
    os.environ["PQK_HOST"] = args.host
    os.environ["PQK_PORT"] = str(args.port)

    import uvicorn
    uvicorn.run("server.app:app", host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
