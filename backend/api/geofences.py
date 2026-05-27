"""
Geofence endpoints (MVP) — read-only for now (used by map + conformance).
"""

from fastapi import APIRouter
from typing import List
import json

from ..models import Geofence
from ..db import get_db

router = APIRouter()


@router.get("", response_model=List[Geofence])
async def list_geofences(active_only: bool = True):
    async with await get_db() as db:
        sql = "SELECT * FROM geofences"
        if active_only:
            sql += " WHERE active = 1"
        rows = await db.execute_fetchall(sql + " ORDER BY id")
        result = []
        for r in rows:
            g = dict(r)
            g["geojson"] = json.loads(g["geojson"])
            result.append(Geofence(**g))
        return result
