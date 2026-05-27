"""
Lightweight async SQLite layer for UAIMP prototype.

Uses aiosqlite + plain SQL (no heavy ORM) for maximum speed and transparency
in a 1-2 week demo. All geospatial work is done with Shapely on Python objects.

Tables:
- aircraft (with fc_model / esc_model for Stellarxxx requirement)
- users (demo accounts only)
- geofences (GeoJSON polygons)
- flight_plans
- telemetry_log (append-only historical + recent snapshots)
- alerts

Seed data creates a realistic starting state (3-4 aircraft, 1 active geofence,
demo users, one historical mission).
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import aiosqlite

DB_PATH = Path(__file__).parent / "uaimp_demo.db"
SCHEMA_VERSION = 1


async def get_db() -> aiosqlite.Connection:
    """Get a connection (callers must use contextlib.aclosing or async with)."""
    conn = await aiosqlite.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


async def init_db() -> None:
    """Create all tables if they do not exist. Idempotent.
    Uses a plain synchronous connection for schema creation (much more reliable
    under uvicorn + uvloop at startup) then falls back to aiosqlite for requests.
    """
    # Use plain sqlite3 for schema bootstrap — avoids aiosqlite thread issues at startup
    import sqlite3 as _sqlite3
    conn = _sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS aircraft (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                callsign TEXT UNIQUE NOT NULL,
                model TEXT NOT NULL DEFAULT 'Generic Quad',
                fc_model TEXT NOT NULL DEFAULT 'SXFC_F722',
                esc_model TEXT NOT NULL DEFAULT 'SXESC-80A',
                max_speed_kmh REAL NOT NULL DEFAULT 65.0,
                endurance_min INTEGER NOT NULL DEFAULT 28,
                home_lat REAL NOT NULL,
                home_lon REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'ready',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin','operator','viewer')),
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS geofences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                geojson TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS flight_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                aircraft_id INTEGER NOT NULL REFERENCES aircraft(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                waypoints TEXT NOT NULL,
                geojson TEXT,
                status TEXT NOT NULL DEFAULT 'planned',
                started_at TEXT,
                completed_at TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS telemetry_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                aircraft_id INTEGER NOT NULL REFERENCES aircraft(id) ON DELETE CASCADE,
                ts TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                alt_m REAL NOT NULL,
                heading_deg REAL NOT NULL,
                speed_kmh REAL NOT NULL,
                battery_pct REAL NOT NULL,
                fc_temp_c REAL,
                esc_status TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                aircraft_id INTEGER NOT NULL REFERENCES aircraft(id) ON DELETE CASCADE,
                type TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                ts TEXT NOT NULL DEFAULT (datetime('now')),
                acknowledged INTEGER NOT NULL DEFAULT 0,
                meta TEXT
            );
        """)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_aircraft_ts ON telemetry_log(aircraft_id, ts)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_alerts_aircraft ON alerts(aircraft_id, ts)")

        conn.commit()
        print("[DB] Schema initialized (version", SCHEMA_VERSION, ")")
    finally:
        conn.close()


async def seed_demo_data(force: bool = False) -> None:
    """Insert realistic demo data (uses sync connection for reliability at startup)."""
    import sqlite3 as _sqlite3

    conn = _sqlite3.connect(DB_PATH)
    try:
        row = conn.execute("SELECT COUNT(*) as c FROM aircraft").fetchone()
        if (row and row[0] > 0) and not force:
            print("[DB] Demo data already present — skipping seed.")
            return

        print("[DB] Seeding demo data...")

        aircraft_rows = [
            ("DRONE-01", "DJI Mavic 3 Enterprise", "SXFC_F722", "SXESC-80A", 72.0, 32, 37.7749, -122.4194),
            ("DRONE-02", "Autel Evo II Dual", "SXFC_F722", "SXESC-80A", 68.0, 29, 37.7831, -122.4103),
            ("DRONE-03", "Custom Build (Stellarxxx)", "SXFC_F722", "SXESC-80A", 58.0, 24, 37.7692, -122.4312),
            ("DRONE-04", "Skydio 2+", "SXFC_F722", "SXESC-80A", 65.0, 27, 37.7912, -122.4078),
        ]

        for callsign, model, fc, esc, spd, end, lat, lon in aircraft_rows:
            conn.execute(
                """INSERT OR IGNORE INTO aircraft 
                   (callsign, model, fc_model, esc_model, max_speed_kmh, endurance_min, home_lat, home_lon, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ready')""",
                (callsign, model, fc, esc, spd, end, lat, lon),
            )

        users = [
            ("admin@demo.local", "admin", "DEMO_ONLY"),
            ("operator@demo.local", "operator", "DEMO_ONLY"),
            ("viewer@demo.local", "viewer", "DEMO_ONLY"),
        ]
        for email, role, pwd_marker in users:
            conn.execute(
                "INSERT OR IGNORE INTO users (email, role, password_hash) VALUES (?, ?, ?)",
                (email, role, pwd_marker),
            )

        geofence_geojson = {
            "type": "Polygon",
            "coordinates": [[
                [-122.428, 37.785],
                [-122.412, 37.785],
                [-122.412, 37.772],
                [-122.428, 37.772],
                [-122.428, 37.785],
            ]]
        }
        conn.execute(
            "INSERT OR IGNORE INTO geofences (name, geojson, active) VALUES (?, ?, 1)",
            ("Downtown No-Fly Demo Zone", json.dumps(geofence_geojson)),
        )

        conn.execute(
            """INSERT OR IGNORE INTO flight_plans 
               (aircraft_id, name, waypoints, status, started_at, completed_at)
               VALUES (1, 'Morning inspection route', ?, 'completed', ?, ?)""",
            (
                json.dumps([
                    {"lat": 37.7749, "lon": -122.4194, "alt_m": 45, "speed_kmh": 32},
                    {"lat": 37.7782, "lon": -122.4155, "alt_m": 55, "speed_kmh": 35},
                    {"lat": 37.7811, "lon": -122.4221, "alt_m": 40, "speed_kmh": 28},
                ]),
                (datetime.utcnow() - timedelta(hours=3)).isoformat(),
                (datetime.utcnow() - timedelta(hours=2, minutes=40)).isoformat(),
            ),
        )

        now = datetime.utcnow()
        for i in range(8):
            ts = (now - timedelta(minutes=20 + i * 2)).isoformat()
            conn.execute(
                """INSERT INTO telemetry_log 
                   (aircraft_id, ts, lat, lon, alt_m, heading_deg, speed_kmh, battery_pct, status)
                   VALUES (1, ?, 37.775 + ?, -122.419 + ?, 52.0, 180.0, 31.0, ?, 'in_mission')""",
                (ts, i * 0.0008, i * 0.0006, 82 - i * 3),
            )

        conn.execute(
            """INSERT INTO alerts (aircraft_id, type, severity, message, ts, acknowledged)
               VALUES (1, 'low_battery', 'warning', 'DRONE-01 battery at 19% — returning to home', ?, 0)""",
            ((now - timedelta(minutes=4)).isoformat(),),
        )

        conn.commit()
        print("[DB] Demo data seeded successfully (4 aircraft with Stellarxxx hardware, 1 geofence, users, history).")
    finally:
        conn.close()


async def fetch_all_aircraft() -> list[dict]:
    """Helper used by early API routes."""
    async with await get_db() as db:
        cur = await db.execute("SELECT * FROM aircraft ORDER BY id")
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


# Convenience sync helper for simulator (runs in same process)
def get_sync_connection() -> sqlite3.Connection:
    """For the simulator thread/task when we want simple sync writes."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
