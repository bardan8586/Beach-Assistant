#!/usr/bin/env bash
# ===========================================================================
# Beach Assistant — WEB demo (lifeguard dashboard)
# ===========================================================================
# Starts the FastAPI backend + the React dashboard with aligned env, then you
# upload a video in the browser and watch live detections / alerts stream in.
#
# Usage:
#   ./scripts/demo_web.sh
#   BACKEND_PORT=8008 ./scripts/demo_web.sh   # if 8000 is taken (e.g. Docker)
#
# What it does:
#   1. Launches uvicorn (backend) and waits for /health.
#   2. Launches Vite (frontend) pointed at the backend's API + WS URLs.
#   3. Ctrl+C stops both.
#
# Then: open the printed dashboard URL and drag tests/data/new.mp4 onto it.
# ===========================================================================
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOSTADDR="127.0.0.1"
BACKEND_PORT="${BACKEND_PORT:-8000}"
API_URL="http://${HOSTADDR}:${BACKEND_PORT}"
WS_URL="ws://${HOSTADDR}:${BACKEND_PORT}"

# --- pick a python for the backend (prefer backend venv, then repo .venv) ---
BACKEND_PY="$REPO/backend/venv/bin/python"
[[ -x "$BACKEND_PY" ]] || BACKEND_PY="$REPO/.venv/bin/python"
[[ -x "$BACKEND_PY" ]] || BACKEND_PY="$(command -v python3)"

if [[ -z "${BACKEND_PY:-}" ]]; then
  echo "❌ No python found for the backend. Create backend/venv and install backend/requirements.txt." >&2
  exit 1
fi

PIDS=()
cleanup() {
  echo ""
  echo "🛑 Shutting down demo..."
  for pid in "${PIDS[@]:-}"; do
    [[ -n "$pid" ]] && kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "============================================================"
echo "🏖️  Beach Assistant — WEB demo"
echo "============================================================"
echo "Backend:   $API_URL   (python: $BACKEND_PY)"
echo "WebSocket: $WS_URL/ws/feed"
echo "============================================================"

# --- 1. backend ---------------------------------------------------------------
(
  cd "$REPO/backend"
  PORT="$BACKEND_PORT" HOST="0.0.0.0" CONF_THRESHOLD="${CONF_THRESHOLD:-0.35}" \
    "$BACKEND_PY" -m uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT"
) &
PIDS+=($!)

echo "⏳ Waiting for backend /health ..."
healthy=""
for _ in $(seq 1 60); do
  body="$(curl -sS --max-time 2 "$API_URL/health" 2>/dev/null || true)"
  if [[ "$body" == *'"status"'*'"healthy"'* ]]; then
    healthy="yes"; break
  fi
  if [[ "$body" == *"<html"* || "$body" == *"Bad Gateway"* ]]; then
    echo "❌ $API_URL/health returned HTML — something else (Docker/nginx?) owns port $BACKEND_PORT." >&2
    echo "   Re-run on a free port:  BACKEND_PORT=8008 ./scripts/demo_web.sh" >&2
    exit 1
  fi
  sleep 0.5
done

if [[ -z "$healthy" ]]; then
  echo "❌ Backend did not become healthy at $API_URL/health" >&2
  exit 1
fi
echo "✅ Backend healthy."

# --- 2. frontend --------------------------------------------------------------
if [[ ! -d "$REPO/frontend/node_modules" ]]; then
  echo "📦 Installing frontend deps (first run)..."
  ( cd "$REPO/frontend" && npm install )
fi

echo "🚀 Starting dashboard (Vite)..."
echo ""
echo "   👉 Open the URL Vite prints below, then drag tests/data/new.mp4 onto the dashboard."
echo ""
(
  cd "$REPO/frontend"
  VITE_API_URL="$API_URL" VITE_WS_URL="$WS_URL" npm run dev
) &
PIDS+=($!)

wait
