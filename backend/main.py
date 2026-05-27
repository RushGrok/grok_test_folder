"""
UAIMP FastAPI application entrypoint.

MVP responsibilities:
- Serve REST API for aircraft, missions, geofences, alerts, users
- WebSocket endpoint for live telemetry + alert broadcasting
- Start/stop the in-process simulator on lifespan
- CORS for local React dev server
- Very lightweight JWT auth (demo only)
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Core imports (populated slice by slice)
# Support running as:
#   uvicorn backend.main:app          (from project root — recommended)
#   cd backend && uvicorn main:app    (from inside backend)
try:
    from .db import init_db, seed_demo_data
    from .api import aircraft, geofences, missions
    from .services.simulator import start_simulator, stop_simulator
    from .services.broadcaster import connect as ws_connect, disconnect as ws_disconnect, broadcast
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from db import init_db, seed_demo_data  # type: ignore
    from api import aircraft, geofences, missions  # type: ignore
    from services.simulator import start_simulator, stop_simulator  # type: ignore
    from services.broadcaster import connect as ws_connect, disconnect as ws_disconnect, broadcast  # type: ignore

app = FastAPI(
    title="UAIMP - Unmanned Aircraft Integrated Management Platform",
    description="Prototype for commercial drone fleet telemetry, monitoring, and visibility (ICAO-aligned concepts)",
    version="0.1.0-prototype",
)

# CORS for local frontend dev (5173) + any future deployed frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",   # common alternative
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: initialize DB, seed demo data, start simulator."""
    print("[UAIMP] Starting up...")

    await init_db()
    await seed_demo_data()
    await start_simulator()

    # Brief pause so background tasks settle
    await asyncio.sleep(0.1)

    print("[UAIMP] DB + demo data + live simulator ready. Connect to /ws for telemetry.")

    yield

    print("[UAIMP] Shutting down...")
    await stop_simulator()
    print("[UAIMP] Clean shutdown complete.")


app.router.lifespan_context = lifespan


# ------------------------------------------------------------------
# Health & root
# ------------------------------------------------------------------

@app.get("/health", tags=["system"])
async def health() -> dict:
    """Simple health check (used by dev scripts and monitoring)."""
    return {
        "status": "ok",
        "service": "uaimp-backend",
        "version": app.version,
        "mode": "prototype-simulation",
    }


@app.get("/", tags=["system"])
async def root() -> dict:
    return {
        "message": "UAIMP backend running. See /docs for OpenAPI.",
        "docs": "/docs",
        "health": "/health",
    }


# ------------------------------------------------------------------
# Routers (MVP slice)
# ------------------------------------------------------------------
app.include_router(aircraft.router, prefix="/api/v1/aircraft", tags=["aircraft"])
app.include_router(geofences.router, prefix="/api/v1/geofences", tags=["geofences"])
app.include_router(missions.router, prefix="/api/v1/missions", tags=["missions"])

# ------------------------------------------------------------------
# Real-time telemetry (WebSocket + ingestion for adapters)
# ------------------------------------------------------------------

from fastapi import WebSocket, WebSocketDisconnect
from .models import TelemetryIngest

@app.websocket("/ws")
async def telemetry_ws(websocket: WebSocket):
    """Clients (frontend map, monitoring dashboards) connect here for live updates."""
    await websocket.accept()
    await ws_connect(websocket)
    try:
        # Keep the connection alive; simulator pushes data to us
        while True:
            # We don't expect much from clients in MVP, but allow pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_disconnect(websocket)


@app.post("/api/v1/telemetry/ingest", status_code=202, tags=["telemetry"])
async def ingest_telemetry(payload: TelemetryIngest):
    """
    Ingestion endpoint for real hardware adapters (MAVLink, DJI SDK, etc.).
    The simulator also uses the same normalization path internally.
    """
    await broadcast({
        "type": "telemetry_ingested",
        "data": payload.model_dump(mode="json"),
        "note": "Real hardware path (stub in MVP)"
    })
    return {"status": "accepted", "aircraft_id": payload.aircraft_id}


@app.post("/api/v1/debug/force-telemetry", tags=["debug"])
async def force_demo_telemetry():
    """Force a broadcast of current agent positions (great for testing the WS without waiting)."""
    from .services.simulator import _agents
    from .models import TelemetrySnapshot
    from datetime import datetime

    sent = 0
    for aid, agent in list(_agents.items())[:4]:
        snap = TelemetrySnapshot(
            aircraft_id=aid,
            ts=datetime.utcnow(),
            lat=round(agent.lat, 6),
            lon=round(agent.lon, 6),
            alt_m=round(agent.alt_m, 1),
            heading_deg=round(agent.heading_deg or 180, 1),
            speed_kmh=round(agent.speed_kmh or 35, 1),
            battery_pct=round(agent.battery_pct, 1),
            status=agent.status,
        )
        await broadcast({"type": "telemetry", "data": snap.model_dump(mode="json")})
        sent += 1
    return {"broadcasted": sent, "message": "Check your WS client"}


@app.post("/api/v1/debug/wind", tags=["debug"])
async def set_wind_debug(speed_kmh: float = 12.0, direction_deg: float = 270.0, gust_kmh: float = 4.0):
    """
    Change the wind affecting all simulated aircraft in real time.
    Great for demonstrating wind drift and crab angles.
    """
    from .services.simulator import set_wind
    set_wind(speed_kmh, direction_deg, gust_kmh)
    return {
        "wind_speed_kmh": speed_kmh,
        "wind_from_deg": direction_deg,
        "gust_kmh": gust_kmh,
        "message": "Wind updated for all drones"
    }


# ------------------------------------------------------------------
# OpenAPI note for demo users
# ------------------------------------------------------------------
# The OpenAPI docs at /docs are the fastest way for stakeholders to explore
# the live API during prototype reviews.


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
