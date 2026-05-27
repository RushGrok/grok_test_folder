# AGENTS.md — Unmanned Aircraft Integrated Management Platform (UAIMP)

This file contains project-specific instructions for Grok (and any future AI coding agents) working in this repository.

## Project Overview
Commercial drone fleet management prototype focused on **real-time telemetry visibility, continuous monitoring (conformance alerts), and operator situational awareness**. 1-2 week functional demo target.

**Primary tech**:
- Backend: FastAPI (Python 3.11+), SQLite + aiosqlite, Shapely (geospatial), Pydantic v2
- Frontend: React 18 + TypeScript + Vite + Tailwind + Leaflet (react-leaflet)
- Real-time: Native WebSockets (FastAPI ↔ browser)
- Simulation-first with clean adapter extension points for real hardware (MAVLink targeting SXFC_F722-class FCs)

## Coding Conventions

### Backend (Python)
- Prefer **async** where natural (WebSockets, DB access via aiosqlite).
- Use **Pydantic v2** models for all API boundaries and internal telemetry normalization.
- Keep the simulator pure and testable — no direct FastAPI imports inside `services/simulator.py` or `conformance.py`.
- GeoJSON (or simple dicts with lat/lon + WKT fallback) for all spatial data. Use Shapely only for server-side calculations (point-in-poly, intersections).
- Error responses: consistent RFC-7807-style Problem Details (or simple JSON with `detail` + `code`).
- Seed data lives in `db.py` (idempotent on startup for demo reliability).
- Type everything. Use `from __future__ import annotations`.

### Frontend (TypeScript/React)
- Strict TypeScript (`strict: true`, no `any` except temporary interop).
- Prefer **functional components + hooks**. Colocate small components.
- API client in `src/lib/api.ts` — typed wrappers around fetch.
- WebSocket handling in `src/lib/ws.ts` — single connection, typed events, auto-reconnect with backoff.
- Map logic: keep Leaflet-specific code inside `MapView.tsx` and small composables. Use GeoJSON FeatureCollections for layers.
- Styling: Tailwind utility classes + a small `components/ui/` set (button, card, badge, dialog, table) modeled after shadcn patterns. Dark theme by default (aviation/monitoring aesthetic — deep slate + cyan accents).
- State: For server data use TanStack Query (or lightweight SWR). For transient UI (selected drone, drawing state) use Zustand or React Context.
- No heavy 3D or commercial map providers in MVP.

### General
- **Vertical slices over layers**: Make a feature work end-to-end (API → sim → WS → UI) before polishing.
- Commit messages: Conventional style (`feat(sim): add battery drain model`, `fix(map): marker rotation on heading change`).
- Every new major slice must include a short manual test note in the PR/description or commit.
- Demo data must "just work" on `git clone && <two commands>` — no manual DB setup.
- Hardware-specific strings (SXFC_F722, SXESC-80A, Stellarxxx) are intentional demo content. Do not remove or genericize without discussion.

## Architecture Preferences (Discovered During Build)

- Simulator runs in the same process as the API (FastAPI lifespan). This gives the fastest "live map" feedback loop for a prototype.
- Telemetry normalization happens once at ingestion/adapter boundary. Both mock and future real adapters emit the same `TelemetrySnapshot` shape.
- Conformance checks (geofence breach, plan deviation, low battery) live in a dedicated `services/conformance.py` module called from the simulator loop. Alerts are first-class persisted entities + real-time events.
- Leaflet + GeoJSON is sufficient and performant for 5 drones + trails + geofences. Only escalate to MapLibre GL or Deck.gl if demonstrable perf problems appear.
- Keep the adapter interface tiny (`start()`, `stop()`, `send_command()`, telemetry callback). Do not over-engineer the MAVLink stub in MVP.

## What to Avoid in MVP Scope

- No Docker / docker-compose (user chose pure SQLite for speed).
- No PostGIS, Redis, Celery, or external message broker.
- No full RBAC matrix or production auth (JWT + 3 seeded roles is enough).
- No video, no 3D globe, no multi-operator collaboration features.
- No external regulatory API calls (LAANC, USS, etc.).

Any of the above can be added in Phase 2 after the core 5 experiences are solid and demoed.

## Running Tests / Verification

- Backend logic tests (simulator + conformance): `pytest backend/` (pure Python, fast).
- Frontend: `npm test` (vitest) + occasional manual Playwright golden path if time allows.
- **Primary verification**: The 10-step manual demo script in the root README. This must pass cleanly on a fresh machine before considering the prototype complete.

## When in Doubt

1. Re-read the approved implementation plan (`~/.grok/sessions/.../plan.md` for this workspace) — it is the source of truth for scope and priorities.
2. Prioritize **operator visibility on the live map** and **trustworthy automated alerts** above everything else.
3. Ask the user for clarification on any feature that would expand the 5 core experiences or the 1-2 week timeline.

---

Last updated: during initial scaffold (see git history for evolution of conventions).
