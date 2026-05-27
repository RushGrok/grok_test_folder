"""
High-fidelity drone simulator for UAIMP prototype.

Features:
- Multiple independent DroneAgent instances
- Realistic movement (haversine + bearing math)
- Battery drain, status machine (ready → in_mission → rtl/low-bat → landed)
- Launches user-defined missions (from FlightPlan)
- Calls conformance checks on every update
- Broadcasts TelemetrySnapshot + new Alerts via the broadcaster

The simulator runs entirely inside the FastAPI process using asyncio tasks.
This gives instant "live map" feel with zero extra infrastructure.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from ..db import get_sync_connection
from ..models import (
    AircraftStatus,
    TelemetrySnapshot,
    Alert,
    AlertType,
    AlertSeverity,
)
from .conformance import check_and_generate_alerts
from .broadcaster import broadcast

# Demo area (San Francisco area — easy to visualize)
DEFAULT_HOME = (37.7749, -122.4194)  # lat, lon

# Tunables for nice demo behavior
UPDATE_INTERVAL = 2.8          # seconds between position updates
CRUISE_SPEED_KMH = 38.0
CLIMB_RATE_MPS = 3.5
BATTERY_DRAIN_PER_MIN = 3.2    # % per minute at cruise
LOW_BATTERY_THRESHOLD = 18

# Simple state machine per drone
@dataclass
class DroneAgent:
    aircraft_id: int
    callsign: str
    fc_model: str
    esc_model: str

    # Current physical state
    lat: float
    lon: float
    alt_m: float = 45.0
    heading_deg: float = 0.0
    speed_kmh: float = 0.0
    battery_pct: float = 87.0
    status: AircraftStatus = AircraftStatus.READY

    # Mission state
    target_waypoints: List[dict] = field(default_factory=list)
    current_wp_index: int = 0
    mission_name: Optional[str] = None

    # Internal
    _task: Optional[asyncio.Task] = None
    _last_update: datetime = field(default_factory=datetime.utcnow)

    async def run(self):
        """Main loop for this drone."""
        while True:
            await self._tick()
            await asyncio.sleep(UPDATE_INTERVAL + random.uniform(-0.4, 0.4))

    async def _tick(self):
        now = datetime.utcnow()
        dt_min = (now - self._last_update).total_seconds() / 60.0
        self._last_update = now

        if self.status == AircraftStatus.READY:
            # Occasionally "take off" for demo drama
            if random.random() < 0.04:
                self.status = AircraftStatus.IN_MISSION
                self.speed_kmh = CRUISE_SPEED_KMH * 0.6
                self.alt_m = 55.0
                self._start_random_mission()
            self._emit_telemetry()
            return

        if self.status == AircraftStatus.IN_MISSION:
            self._fly_toward_current_waypoint(dt_min)
            self._drain_battery(dt_min)

            # Check if we reached current waypoint
            if self._reached_current_wp():
                self.current_wp_index += 1
                if self.current_wp_index >= len(self.target_waypoints):
                    self._complete_mission()
                else:
                    self._turn_toward_next_wp()

            self._emit_telemetry()

            # Random low-battery or lost-link drama
            if self.battery_pct < LOW_BATTERY_THRESHOLD and random.random() < 0.3:
                await self._trigger_rtl("low_battery")

        elif self.status == AircraftStatus.MAINTENANCE:
            # Stay on ground for a while
            if random.random() < 0.02:
                self.status = AircraftStatus.READY
                self.battery_pct = 96.0
                self._emit_telemetry()

    def _start_random_mission(self):
        """Create a short interesting route for demo purposes."""
        base_lat, base_lon = self.lat, self.lon
        self.target_waypoints = [
            {"lat": base_lat + 0.012, "lon": base_lon - 0.009, "alt_m": 65, "speed_kmh": 42},
            {"lat": base_lat + 0.019, "lon": base_lon + 0.014, "alt_m": 48, "speed_kmh": 35},
            {"lat": base_lat + 0.007, "lon": base_lon + 0.022, "alt_m": 55, "speed_kmh": 38},
            {"lat": base_lat - 0.004, "lon": base_lon + 0.008, "alt_m": 40, "speed_kmh": 30},
        ]
        self.current_wp_index = 0
        self.mission_name = f"Auto patrol {random.randint(10,99)}"
        self._turn_toward_next_wp()

    def _fly_toward_current_waypoint(self, dt_min: float):
        if not self.target_waypoints:
            return

        wp = self.target_waypoints[self.current_wp_index]
        target_lat, target_lon = wp["lat"], wp["lon"]
        target_alt = wp.get("alt_m", 50)

        # Calculate bearing and distance
        dist_km, bearing = self._haversine_distance_bearing(
            self.lat, self.lon, target_lat, target_lon
        )

        if dist_km < 0.03:  # ~30m — consider arrived
            self.lat = target_lat
            self.lon = target_lon
            return

        # Move
        speed_kmh = wp.get("speed_kmh", CRUISE_SPEED_KMH)
        distance_this_tick = (speed_kmh / 60.0) * dt_min

        if distance_this_tick >= dist_km:
            self.lat = target_lat
            self.lon = target_lon
        else:
            ratio = distance_this_tick / dist_km
            self.lat = self.lat + (target_lat - self.lat) * ratio
            self.lon = self.lon + (target_lon - self.lon) * ratio

        self.heading_deg = bearing
        self.speed_kmh = speed_kmh

        # Simple altitude smoothing
        alt_diff = target_alt - self.alt_m
        self.alt_m += max(min(alt_diff, CLIMB_RATE_MPS * 60 * dt_min), -CLIMB_RATE_MPS * 60 * dt_min)

    def _drain_battery(self, dt_min: float):
        drain = BATTERY_DRAIN_PER_MIN * dt_min * random.uniform(0.85, 1.15)
        self.battery_pct = max(4.0, self.battery_pct - drain)

        if self.battery_pct < 12 and self.status == AircraftStatus.IN_MISSION:
            # Force RTL behavior
            self.target_waypoints = [{"lat": self.lat - 0.003, "lon": self.lon - 0.004, "alt_m": 30}]
            self.current_wp_index = 0

    def _reached_current_wp(self) -> bool:
        if not self.target_waypoints:
            return True
        wp = self.target_waypoints[self.current_wp_index]
        dist, _ = self._haversine_distance_bearing(self.lat, self.lon, wp["lat"], wp["lon"])
        return dist < 0.04  # ~40 meters

    def _turn_toward_next_wp(self):
        if not self.target_waypoints or self.current_wp_index >= len(self.target_waypoints):
            return
        wp = self.target_waypoints[self.current_wp_index]
        _, bearing = self._haversine_distance_bearing(self.lat, self.lon, wp["lat"], wp["lon"])
        self.heading_deg = bearing

    def _complete_mission(self):
        self.status = AircraftStatus.READY
        self.speed_kmh = 0.0
        self.target_waypoints = []
        self.current_wp_index = 0
        self.mission_name = None
        # Land near home
        self.alt_m = 8.0

    async def _trigger_rtl(self, reason: str):
        self.status = AircraftStatus.IN_MISSION  # still flying
        # Head roughly toward a safe landing spot
        self.target_waypoints = [
            {"lat": self.lat - 0.008, "lon": self.lon - 0.011, "alt_m": 25, "speed_kmh": 28}
        ]
        self.current_wp_index = 0

        # Create an alert
        alert = Alert(
            id=0,
            aircraft_id=self.aircraft_id,
            type=AlertType.LOST_LINK if reason == "lost_link" else AlertType.LOW_BATTERY,
            severity=AlertSeverity.CRITICAL,
            message=f"{self.callsign} initiated RTL due to {reason}",
        )
        # Persist + broadcast will happen on next telemetry emit via conformance

    def _emit_telemetry(self):
        """Create snapshot, run conformance, broadcast."""
        snap = TelemetrySnapshot(
            aircraft_id=self.aircraft_id,
            ts=datetime.utcnow(),
            lat=round(self.lat, 6),
            lon=round(self.lon, 6),
            alt_m=round(self.alt_m, 1),
            heading_deg=round(self.heading_deg, 1),
            speed_kmh=round(self.speed_kmh, 1),
            battery_pct=round(self.battery_pct, 1),
            fc_temp_c=round(38 + random.uniform(-3, 7), 1),
            esc_status="normal" if self.battery_pct > 25 else "warm",
            status=self.status,
        )

        # Run conformance (may create alerts)
        # We run it in a fire-and-forget way so the loop stays fast
        asyncio.create_task(self._check_and_broadcast(snap))

    async def _check_and_broadcast(self, snap: TelemetrySnapshot):
        new_alerts = await check_and_generate_alerts(snap)

        # Always broadcast the telemetry
        await broadcast({
            "type": "telemetry",
            "data": snap.model_dump(mode="json"),
        })

        # Broadcast any new alerts
        for alert in new_alerts:
            await broadcast({
                "type": "alert",
                "data": alert.model_dump(mode="json"),
            })

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    @staticmethod
    def _haversine_distance_bearing(lat1, lon1, lat2, lon2) -> Tuple[float, float]:
        """Return (distance_km, bearing_deg)"""
        R = 6371.0  # Earth radius km
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
             math.sin(dlon / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        dist_km = R * c

        y = math.sin(dlon) * math.cos(math.radians(lat2))
        x = (math.cos(math.radians(lat1)) * math.sin(math.radians(lat2)) -
             math.sin(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.cos(dlon))
        bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
        return dist_km, bearing


# ----------------------------------------------------------------------
# Global simulator management
# ----------------------------------------------------------------------

_agents: Dict[int, DroneAgent] = {}
_simulator_task: Optional[asyncio.Task] = None


async def start_simulator():
    """Called from FastAPI lifespan. Spawns agents for all aircraft in DB."""
    global _simulator_task

    conn = get_sync_connection()
    rows = conn.execute("SELECT id, callsign, fc_model, esc_model, home_lat, home_lon FROM aircraft").fetchall()
    conn.close()

    for row in rows:
        agent = DroneAgent(
            aircraft_id=row["id"],
            callsign=row["callsign"],
            fc_model=row["fc_model"],
            esc_model=row["esc_model"],
            lat=row["home_lat"],
            lon=row["home_lon"],
        )
        agent.battery_pct = random.uniform(68, 91)
        _agents[row["id"]] = agent
        agent._task = asyncio.create_task(agent.run())

        # Force 2-3 drones airborne immediately for a great demo experience
        if row["id"] in (1, 2, 3):
            agent.status = AircraftStatus.IN_MISSION
            agent.speed_kmh = 36.0
            agent.alt_m = 58.0
            agent._start_random_mission()

    print(f"[SIM] Started {len(_agents)} virtual aircraft (several already airborne for demo)")

    # Immediate test broadcast so clients see something right away
    asyncio.create_task(_initial_demo_broadcast())

    # Background "occasional maintenance" drama
    _simulator_task = asyncio.create_task(_maintenance_loop())


async def stop_simulator():
    for agent in _agents.values():
        if agent._task:
            agent._task.cancel()
    _agents.clear()
    print("[SIM] All agents stopped")


async def _maintenance_loop():
    """Occasionally put a drone into maintenance for demo variety."""
    while True:
        await asyncio.sleep(45)
        if _agents:
            victim = random.choice(list(_agents.values()))
            if victim.status == AircraftStatus.READY:
                victim.status = AircraftStatus.MAINTENANCE
                victim.speed_kmh = 0.0
                victim._emit_telemetry()


async def _initial_demo_broadcast():
    """Fire a couple of demo telemetry packets immediately so the WS has data on first connect."""
    await asyncio.sleep(0.8)
    for aid, agent in list(_agents.items())[:3]:
        if agent.status == AircraftStatus.IN_MISSION:
            snap = TelemetrySnapshot(
                aircraft_id=aid,
                ts=datetime.utcnow(),
                lat=round(agent.lat, 6),
                lon=round(agent.lon, 6),
                alt_m=round(agent.alt_m, 1),
                heading_deg=round(agent.heading_deg, 1),
                speed_kmh=round(agent.speed_kmh, 1),
                battery_pct=round(agent.battery_pct, 1),
                fc_temp_c=41.2,
                esc_status="normal",
                status=agent.status,
            )
            await broadcast({"type": "telemetry", "data": snap.model_dump(mode="json")})
    print("[SIM] Initial demo telemetry broadcast sent")


def launch_mission_for_aircraft(aircraft_id: int, waypoints: List[dict], mission_name: str = "User mission"):
    """Called by the future mission API to take control of a drone."""
    agent = _agents.get(aircraft_id)
    if not agent:
        return False

    agent.target_waypoints = waypoints
    agent.current_wp_index = 0
    agent.mission_name = mission_name
    agent.status = AircraftStatus.IN_MISSION
    agent.speed_kmh = CRUISE_SPEED_KMH * 0.7
    agent._turn_toward_next_wp()
    return True
