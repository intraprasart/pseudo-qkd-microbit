"""FastAPI application: the intermediary between the micro:bits and the browser.

* Owns the BLE link (Alice + Bob) and the protocol engine.
* Streams every event to the dashboard over a WebSocket.
* Exposes a small REST API the dashboard uses to drive a session.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config
from .ble_manager import make_ble_manager
from .events import EventBus
from .protocol_engine import ProtocolEngine

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


class App:
    """Holds the long-lived singletons for one server process."""

    def __init__(self) -> None:
        self.bus = EventBus()
        self.ble = make_ble_manager(self.bus)
        self.engine = ProtocolEngine(self.bus, self.ble)
        self._connecting = False

    async def connect(self) -> None:
        if self._connecting or self.ble.both_ready():
            return
        self._connecting = True
        try:
            await self.ble.start()
        except Exception as exc:  # surfaced to the dashboard, never crashes the server
            await self.bus.publish("status", {"mode": config.RUN_MODE, "error": str(exc)})
        finally:
            self._connecting = False


state = App()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await state.bus.publish(
        "status",
        {"mode": config.RUN_MODE,
         "message": f"Server up in '{config.RUN_MODE}' mode. Click Connect."},
    )
    yield
    await state.engine.stop_session()
    await state.ble.stop()


app = FastAPI(title="Pseudo-QKD micro:bit Demonstrator", lifespan=lifespan)


# --- REST API ------------------------------------------------------------
class SessionRequest(BaseModel):
    rounds: int = 16
    noise: float = 0.02
    eve_enabled: bool = False
    mode: str = "auto"
    auto_delay_s: float = 0.6


@app.get("/api/status")
async def status() -> JSONResponse:
    return JSONResponse({
        "mode": config.RUN_MODE,
        "connections": state.ble.connected,
        "both_ready": state.ble.both_ready(),
        "running": state.engine.is_running(),
    })


@app.post("/api/connect")
async def connect() -> JSONResponse:
    asyncio.create_task(state.connect())
    return JSONResponse({"ok": True, "message": "Connecting to micro:bits..."})


@app.post("/api/session/start")
async def session_start(req: SessionRequest) -> JSONResponse:
    params = config.SessionParams(
        rounds=req.rounds, noise=req.noise, eve_enabled=req.eve_enabled,
        mode=req.mode, auto_delay_s=req.auto_delay_s,
    )
    try:
        await state.engine.start_session(params)
    except RuntimeError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=409)
    return JSONResponse({"ok": True})


@app.post("/api/session/step")
async def session_step() -> JSONResponse:
    state.engine.step()
    return JSONResponse({"ok": True})


@app.post("/api/session/stop")
async def session_stop() -> JSONResponse:
    await state.engine.stop_session()
    return JSONResponse({"ok": True})


# --- WebSocket -----------------------------------------------------------
@app.websocket("/ws")
async def ws(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        async for event in state.bus.subscribe():
            await websocket.send_json(event)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass


# --- Static dashboard ----------------------------------------------------
@app.get("/")
async def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
