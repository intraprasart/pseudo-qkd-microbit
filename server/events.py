"""A tiny async pub/sub bus.

The protocol engine and BLE layer publish events; every connected WebSocket
client subscribes and forwards them to the browser. The bus also keeps the
latest snapshot of each "sticky" event type so a client that connects mid-run
can immediately render the current state.
"""
from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator

# Event types whose most recent payload is replayed to new subscribers.
STICKY = {"status", "connections", "summary", "session_state"}


class EventBus:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._snapshot: dict[str, dict] = {}

    async def publish(self, event_type: str, payload: dict) -> None:
        event = {"type": event_type, "payload": payload}
        if event_type in STICKY:
            self._snapshot[event_type] = event
        for q in list(self._subscribers):
            # Drop events for slow consumers rather than blocking the engine.
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    async def subscribe(self) -> AsyncIterator[dict]:
        q: asyncio.Queue = asyncio.Queue(maxsize=256)
        self._subscribers.add(q)
        try:
            # Replay current sticky state first.
            for event in self._snapshot.values():
                yield event
            while True:
                yield await q.get()
        finally:
            self._subscribers.discard(q)

    def snapshot(self) -> dict[str, Any]:
        return {k: v["payload"] for k, v in self._snapshot.items()}
