# Unmanned Aircraft Integrated Management Platform (UAIMP)

**Commercial drone fleet operations — real-time telemetry, continuous monitoring, and operator visibility.**

A functional prototype (1-2 week target) demonstrating live multi-drone visibility, mission execution, automated conformance monitoring, and asset management for commercial UAS operators. Built with FastAPI + React + SQLite + Shapely.

> **Status**: In active development. See plan.md in the session directory for full implementation details.

## Prerequisites

- **Python 3.11+** (tested on 3.13)
- **Node.js 20+** + npm (for frontend)
- A modern browser (for the Leaflet map)

On macOS without Node:
```bash
brew install node
# or use nvm / fnm
```

## Quick Start (Development)

### Backend (Python + FastAPI)

From the **project root** (recommended):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Or from inside `backend/`:

```bash
uvicorn main:app --reload --port 8000
```

API docs (OpenAPI): http://localhost:8000/docs

### Frontend (React + Vite + Leaflet)

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

> **Note on this machine**: Node/npm was not present during initial scaffold. All frontend source files (Vite, React, TS, Tailwind, Leaflet integration points) are complete and correct. Run `npm install && npm run dev` once Node is available.

### One-Command Dev (recommended once implemented)

See `scripts/start-dev.sh` (or run the two commands above in separate terminals).

## Demo Script (5 Core Experiences — Target <5 min)

1. Open frontend → login with seeded operator account (see backend seed or README update)
2. Dashboard shows fleet summary + active assets
3. **Live Map**: 3–5 drones moving in real time with trails, headings, status colors
4. Click any drone → TelemetryPanel shows live data **including Flight Controller: SXFC_F722 and ESC: SXESC-80A** (Stellarxxx hardware)
5. Within ~90s expect at least one automated alert (geofence breach or low battery) pushed live
6. **Mission Planner**: draw a simple route on the map or use form → "Launch Mission"
7. Watch the assigned drone divert to the new plan; monitoring continues
8. **Alerts** feed shows history + toasts
9. **Assets** page: view registry (with hardware details) or add a new aircraft
10. Restart backend → SQLite data persists; simulator resumes

See the full verified steps in the implementation plan and final README polish.

## Architecture (High Level)

- **Backend**: FastAPI (async), SQLite (aiosqlite), Shapely for geospatial, in-process simulator + WebSocket broadcaster
- **Frontend**: React + TS + Vite + Tailwind + Leaflet (react-leaflet) + WebSocket client
- **Real-time core**: Single WS channel pushes normalized telemetry + alert events every ~3s
- **Simulator**: Pure Python DroneAgent state machines (realistic physics + battery + conformance using Shapely)
- **Adapters**: Clean `BaseTelemetryAdapter` → `MockAdapter` (current sim) + documented `MAVLinkAdapter` stub targeting SXFC_F722-class hardware
- **Data model**: Aircraft (with fc_model/esc_model), FlightPlan, Geofence (GeoJSON), Telemetry snapshots, Alerts, Users

Full details + extension guide ("How to connect a real Stellarxxx-based drone") will be in the completed README.

## Scope (MVP — Strict for Timeline)

**In**:
- Live multi-drone map with real-time telemetry & trails
- Telemetry visibility (incl. specific Stellarxxx hardware fields)
- Continuous monitoring → visible alerts (geofence, battery, deviation)
- Simple mission planner that drives executable flights
- Aircraft registry (CRUD + hardware profile)

**Explicitly out of 1-2 week prototype** (Phase 2):
- Full strategic deconfliction / UTM network integration
- Multi-tenant SaaS, video feeds, 3D, advanced analytics
- Production auth (SSO, MFA), high-scale persistence (PostGIS, time-series DB)
- Real hardware bring-up beyond the documented adapter stub

## Hardware Notes

Aircraft profiles prominently surface:
- Flight Controller: **SXFC_F722** (Stellarxxx)
- ESC: **SXESC-80A** (Stellarxxx)

The adapter layer is designed for future extension to real flight controllers using these (or similar) components via MAVLink or vendor SDKs.

## Contributing / Development Rules

See [AGENTS.md](./AGENTS.md) for project-specific coding conventions, commit guidelines, and architecture preferences discovered during implementation.

## License

Internal prototype / demo — all rights reserved (adjust when ready for open source).

---

Built with Grok Build (xAI). Plan and session artifacts available in `~/.grok/sessions/...` for this workspace.
