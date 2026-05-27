"""
Ultra-simple in-process WebSocket broadcaster for the prototype.

In a real system this would be Redis + pub/sub or a proper message broker.
For the 1-2 week demo this is perfect: fast, zero deps, works in the same process
as the simulator.
"""

from __future__ import annotations

import asyncio
from typing import Set

from fastapi import WebSocket

_active_connections: Set[WebSocket] = set()
_lock = asyncio.Lock()


async def connect(ws: WebSocket) -> None:
    async with _lock:
        _active_connections.add(ws)


async def disconnect(ws: WebSocket) -> None:
    async with _lock:
        _active_connections.discard(ws)


async def broadcast(message: dict) -> None:
    """Send a JSON-serializable message to every connected client."""
    # We copy to avoid mutation during iteration
    async with _lock:
        targets = list(_active_connections)

    dead: list[WebSocket] = []
    for ws in targets:
        try:
            await ws.send_json(message)
        except Exception:
            dead.append(ws)

    if dead:
        async with _lock:
            for ws in dead:
                _active_connections.discard(ws)
