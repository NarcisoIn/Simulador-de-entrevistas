#!/usr/bin/env bash
# Backend :8000 con recarga + astro dev :4321 (proxy a /api y /ws). Ctrl+C detiene ambos.
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
trap 'kill 0' EXIT INT TERM
(cd "$RAIZ/backend" && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app \
    --ws-max-size "${WS_MAX_SIZE:-10485760}") &
if [ -f "$RAIZ/frontend/package.json" ]; then
  (cd "$RAIZ/frontend" && npm run dev -- --host 127.0.0.1 --port 4321) &
else
  echo "frontend/package.json no existe todavía: solo se levanta el backend."
fi
wait
