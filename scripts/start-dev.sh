#!/usr/bin/env bash
# UAIMP one-command dev launcher (prototype)
# Runs backend and frontend in parallel using simple background processes.
# For production-like use later: consider concurrently, tmux, or docker.

set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "🚀 Starting UAIMP prototype (backend + frontend)..."

# Backend
(
  cd "$BACKEND_DIR"
  echo "  → Backend: uvicorn on :8000"
  # Use python -m to avoid shebang issues
  python -m uvicorn main:app --reload --port 8000 &
  BACKEND_PID=$!
  trap "kill $BACKEND_PID 2>/dev/null || true" EXIT
  wait $BACKEND_PID
) &

# Frontend
(
  cd "$FRONTEND_DIR"
  echo "  → Frontend: Vite on :5173"
  npm run dev
) &

wait
