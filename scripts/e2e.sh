#!/usr/bin/env bash
# Compila Astro, levanta el backend con AI_MODE=mock sirviendo el frontend y corre Playwright.
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PUERTO="${E2E_PORT:-8000}"
export PORT="$PUERTO"  # origenes_ws usa PORT para aceptar el WebSocket
if curl -s -o /dev/null "http://127.0.0.1:$PUERTO/"; then
  echo "El puerto $PUERTO ya está en uso (¿make run abierto?). Ciérralo o usa E2E_PORT=8765 make e2e"; exit 1
fi
if [ -f "$RAIZ/frontend/package.json" ]; then
  (cd "$RAIZ/frontend" && npm run build)
fi
(cd "$RAIZ/backend" && AI_MODE=mock SERVE_FRONTEND=1 PRECARGAR_MODELOS=0 \
  uv run uvicorn app.main:app --host 127.0.0.1 --port "$PUERTO" --ws-max-size 10485760) &
PID=$!
trap 'kill $PID 2>/dev/null || true' EXIT INT TERM
for _ in $(seq 1 60); do
  curl -sf "http://127.0.0.1:$PUERTO/api/salud" >/dev/null && break
  sleep 0.5
done
curl -sf "http://127.0.0.1:$PUERTO/api/salud" >/dev/null || { echo "El backend no arrancó"; exit 1; }
if [ -f "$RAIZ/e2e/package.json" ]; then
  cd "$RAIZ/e2e"
elif [ -f "$RAIZ/frontend/playwright.config.ts" ]; then
  cd "$RAIZ/frontend"
else
  echo "No hay pruebas e2e todavía (e2e/package.json)."; exit 1
fi
E2E_BASE_URL="http://localhost:$PUERTO" npx playwright test "$@"
