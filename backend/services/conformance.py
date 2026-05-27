"""
Conformance monitoring logic for UAIMP prototype.

Checks performed on every telemetry update:
- Geofence breach (using Shapely)
- Low battery
- (Future) Plan deviation

These produce Alert objects that get persisted and broadcast.
"""

from __future__ import annotations

import json
from typing import List, Optional

from shapely.geometry import Point, shape

from ..db import get_db, get_sync_connection
from ..models import Alert, AlertType, AlertSeverity, TelemetrySnapshot, Geofence


async def check_and_generate_alerts(telemetry: TelemetrySnapshot) -> List[Alert]:
    """
    Run all conformance checks for a new telemetry snapshot.
    Returns list of newly created Alert objects (may be empty).
    """
    alerts: List[Alert] = []

    # 1. Geofence breach (most important for demo)
    breach_alert = await _check_geofence_breach(telemetry)
    if breach_alert:
        alerts.append(breach_alert)

    # 2. Low battery
    low_bat_alert = _check_low_battery(telemetry)
    if low_bat_alert:
        alerts.append(low_bat_alert)

    # Persist any new alerts
    if alerts:
        await _persist_alerts(alerts)

    return alerts


async def _check_geofence_breach(telemetry: TelemetrySnapshot) -> Optional[Alert]:
    """Return an alert if the current position is inside any active geofence."""
    point = Point(telemetry.lon, telemetry.lat)  # Shapely uses (x=lon, y=lat)

    async with await get_db() as db:
        rows = await db.execute_fetchall(
            "SELECT id, name, geojson FROM geofences WHERE active = 1"
        )

    for row in rows:
        try:
            geojson = json.loads(row["geojson"])
            polygon = shape(geojson)
            if polygon.contains(point) or polygon.touches(point):
                return Alert(
                    id=0,  # will be set on insert
                    aircraft_id=telemetry.aircraft_id,
                    type=AlertType.GEOFENCE_BREACH,
                    severity=AlertSeverity.CRITICAL,
                    message=f"{telemetry.aircraft_id} breached geofence '{row['name']}'",
                    meta={"geofence_id": row["id"], "geofence_name": row["name"]},
                )
        except Exception:
            continue  # bad geojson in DB — ignore for prototype

    return None


def _check_low_battery(telemetry: TelemetrySnapshot) -> Optional[Alert]:
    """Simple threshold check."""
    if telemetry.battery_pct < 20:
        return Alert(
            id=0,
            aircraft_id=telemetry.aircraft_id,
            type=AlertType.LOW_BATTERY,
            severity=AlertSeverity.WARNING if telemetry.battery_pct > 10 else AlertSeverity.CRITICAL,
            message=f"Low battery on aircraft {telemetry.aircraft_id}: {telemetry.battery_pct:.0f}%",
            meta={"battery_pct": telemetry.battery_pct},
        )
    return None


async def _persist_alerts(alerts: List[Alert]) -> None:
    """Insert alerts into the DB."""
    async with await get_db() as db:
        for alert in alerts:
            await db.execute(
                """INSERT INTO alerts (aircraft_id, type, severity, message, ts, acknowledged, meta)
                   VALUES (?, ?, ?, ?, datetime('now'), 0, ?)""",
                (
                    alert.aircraft_id,
                    alert.type.value,
                    alert.severity.value,
                    alert.message,
                    json.dumps(alert.meta) if alert.meta else None,
                ),
            )
        await db.commit()
