"""
Aircraft REST endpoints (MVP).

GET  /api/v1/aircraft          -> list all (with hardware fields)
POST /api/v1/aircraft          -> create new (supports Stellarxxx hardware)
GET  /api/v1/aircraft/{id}     -> detail
"""

from fastapi import APIRouter, HTTPException
from typing import List

from ..models import Aircraft, AircraftCreate
from ..db import fetch_all_aircraft, get_db
import json

router = APIRouter()


@router.get("", response_model=List[Aircraft])
async def list_aircraft():
    rows = await fetch_all_aircraft()
    # Map status string -> enum is handled by Pydantic from_attributes in real flow
    return [Aircraft(**{**r, "status": r["status"]}) for r in rows]


@router.post("", response_model=Aircraft, status_code=201)
async def create_aircraft(payload: AircraftCreate):
    async with await get_db() as db:
        cur = await db.execute(
            """INSERT INTO aircraft 
               (callsign, model, fc_model, esc_model, max_speed_kmh, endurance_min, home_lat, home_lon, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ready')""",
            (
                payload.callsign,
                payload.model,
                payload.fc_model,
                payload.esc_model,
                payload.max_speed_kmh,
                payload.endurance_min,
                payload.home_lat,
                payload.home_lon,
            ),
        )
        await db.commit()
        new_id = cur.lastrowid

        row = await db.execute_fetchone("SELECT * FROM aircraft WHERE id = ?", (new_id,))
        return Aircraft(**{**dict(row), "status": row["status"]})


@router.get("/{aircraft_id}", response_model=Aircraft)
async def get_aircraft(aircraft_id: int):
    async with await get_db() as db:
        row = await db.execute_fetchone("SELECT * FROM aircraft WHERE id = ?", (aircraft_id,))
        if not row:
            raise HTTPException(404, "Aircraft not found")
        return Aircraft(**{**dict(row), "status": row["status"]})
