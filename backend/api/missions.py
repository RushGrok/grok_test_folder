"""
Missions / Flight Plans API for UAIMP.

This router closes the loop between the frontend mission planner and the live simulator.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from typing import List

from pydantic import BaseModel

from ..services.simulator import launch_mission_for_aircraft
from ..db import get_db
import json

router = APIRouter()


class MissionLaunchRequest(BaseModel):
    """Request body for launching a user-defined mission."""
    name: str
    waypoints: List[dict]  # [{lat, lon, alt_m, speed_kmh}, ...]


class MissionLaunchResponse(BaseModel):
    success: bool
    aircraft_id: int
    mission_name: str
    message: str


@router.post("/aircraft/{aircraft_id}/mission", response_model=MissionLaunchResponse, tags=["missions"])
async def launch_mission(aircraft_id: int, payload: MissionLaunchRequest):
    """
    Launch a user-defined mission on a specific aircraft.
    
    The simulator will immediately take control of the drone and fly the provided waypoints.
    This is the core "user mission execution" feature for the Drone Simulation layer.
    """
    # Basic validation
    if not payload.waypoints or len(payload.waypoints) < 2:
        raise HTTPException(400, "Mission must have at least 2 waypoints")

    # Call the simulator
    success = launch_mission_for_aircraft(
        aircraft_id=aircraft_id,
        waypoints=payload.waypoints,
        mission_name=payload.name
    )

    if not success:
        raise HTTPException(404, f"Aircraft {aircraft_id} not found in active simulation")

    # Optionally persist the flight plan to DB (for history / future replay)
    try:
        async with await get_db() as db:
            await db.execute(
                """INSERT INTO flight_plans (aircraft_id, name, waypoints, status, started_at)
                   VALUES (?, ?, ?, 'active', datetime('now'))""",
                (aircraft_id, payload.name, json.dumps(payload.waypoints))
            )
            await db.commit()
    except Exception:
        # Non-fatal for prototype
        pass

    return MissionLaunchResponse(
        success=True,
        aircraft_id=aircraft_id,
        mission_name=payload.name,
        message=f"Mission '{payload.name}' launched on aircraft {aircraft_id}"
    )


@router.get("/aircraft/{aircraft_id}/mission/active", tags=["missions"])
async def get_active_mission(aircraft_id: int):
    """Return the currently active mission for a drone (if any)."""
    from ..services.simulator import _agents  # internal but useful for prototype

    agent = _agents.get(aircraft_id)
    if not agent:
        raise HTTPException(404, "Aircraft not active in simulation")

    return {
        "aircraft_id": aircraft_id,
        "mission_name": agent.mission_name,
        "current_waypoint_index": agent.current_wp_index,
        "target_waypoints": agent.target_waypoints,
        "status": agent.status,
    }
