"""
Pydantic v2 models for UAIMP prototype.

These are the source of truth for:
- API request/response shapes
- Internal telemetry normalization (used by simulator + future adapters)
- SQLite row <-> Python object mapping (simple, no heavy ORM)
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field, ConfigDict


# ------------------------------------------------------------------
# Enums
# ------------------------------------------------------------------

class AircraftStatus(str, Enum):
    READY = "ready"
    IN_MISSION = "in_mission"
    MAINTENANCE = "maintenance"
    OFFLINE = "offline"


class AlertSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertType(str, Enum):
    GEOFENCE_BREACH = "geofence_breach"
    LOW_BATTERY = "low_battery"
    PLAN_DEVIATION = "plan_deviation"
    LOST_LINK = "lost_link"
    OTHER = "other"


# ------------------------------------------------------------------
# Core domain models (used everywhere)
# ------------------------------------------------------------------

class Aircraft(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    callsign: str
    model: str = "Generic Quad"
    # Hardware profile (key requirement from user)
    fc_model: str = "SXFC_F722"          # Stellarxxx flight controller
    esc_model: str = "SXESC-80A"         # Stellarxxx ESC
    max_speed_kmh: float = 65.0
    endurance_min: int = 28
    home_lat: float
    home_lon: float
    status: AircraftStatus = AircraftStatus.READY
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TelemetrySnapshot(BaseModel):
    """Normalized live (or logged) telemetry — emitted by both Mock and real adapters."""
    model_config = ConfigDict(from_attributes=True)

    aircraft_id: int
    ts: datetime
    lat: float
    lon: float
    alt_m: float
    heading_deg: float
    speed_kmh: float
    battery_pct: float
    signal_dbm: Optional[int] = None
    fc_temp_c: Optional[float] = None          # hardware-specific (SXFC_F722)
    esc_status: Optional[str] = None           # e.g. "normal", "overcurrent"
    status: AircraftStatus


class Geofence(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    geojson: dict  # Polygon or MultiPolygon in GeoJSON
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)


class FlightPlan(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    aircraft_id: int
    name: str
    waypoints: list[dict]  # [{lat, lon, alt_m, speed_kmh, eta?}]
    geojson: Optional[dict] = None  # LineString representation
    status: Literal["planned", "active", "completed", "aborted"] = "planned"
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class Alert(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    aircraft_id: int
    type: AlertType
    severity: AlertSeverity
    message: str
    ts: datetime = Field(default_factory=datetime.utcnow)
    acknowledged: bool = False
    meta: Optional[dict] = None


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: Literal["admin", "operator", "viewer"]
    # password_hash stored separately in real table for demo


# ------------------------------------------------------------------
# API request/response helpers (filled as routes are added)
# ------------------------------------------------------------------

class AircraftCreate(BaseModel):
    callsign: str
    model: str = "Generic Quad"
    fc_model: str = "SXFC_F722"
    esc_model: str = "SXESC-80A"
    home_lat: float
    home_lon: float
    max_speed_kmh: float = 65.0
    endurance_min: int = 28


class TelemetryIngest(BaseModel):
    """Payload accepted from any adapter (mock or real hardware)."""
    aircraft_id: int
    lat: float
    lon: float
    alt_m: float
    heading_deg: float
    speed_kmh: float
    battery_pct: float
    fc_temp_c: Optional[float] = None
    esc_status: Optional[str] = None
