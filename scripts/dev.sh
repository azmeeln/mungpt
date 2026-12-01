#!/usr/bin/env bash
# MunGPT — start backend and frontend for local development (bash / MSYS / macOS / Linux).
# Usage: ./scripts/dev.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_PORT="${MUNGPT_PORT:-8010}"

cleanup() {
  echo
  echo "Stopping MunGPT…"
  [[ -n "${API_PID:-}" ]] && kill "$API_PID" 2>/dev/null || true
  [[ -n "${WEB_PID:-}" ]] && kill "$WEB_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "→ backend  http://127.0.0.1:${API_PORT}"
(cd "$ROOT/backend" && python -m uvicorn app.main:app --host 127.0.0.1 --port "$API_PORT") &
API_PID=$!

sleep 4

echo "→ frontend http://127.0.0.1:5173"
(cd "$ROOT/frontend" && npm run dev -- --host 127.0.0.1) &
WEB_PID=$!

wait
