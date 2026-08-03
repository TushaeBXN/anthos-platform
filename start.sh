#!/bin/bash
set -e

# ── Anthos Intelligence Platform — start script ─────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

cleanup() {
  echo ""
  echo "Shutting down..."
  kill "$OLLAMA_PID" "$API_PID" "$FRONTEND_PID" 2>/dev/null
  wait "$OLLAMA_PID" "$API_PID" "$FRONTEND_PID" 2>/dev/null
  exit 0
}
trap cleanup INT TERM

# ── Kill any stale servers ───────────────────────────────────────────────────
for PORT in 8000 3000; do
  PIDS=$(lsof -ti :$PORT 2>/dev/null)
  if [ -n "$PIDS" ]; then
    echo "Killing stale process on port $PORT..."
    kill $PIDS 2>/dev/null
  fi
done
sleep 1

# ── Ollama ───────────────────────────────────────────────────────────────────
if pgrep -x ollama >/dev/null 2>&1; then
  echo "[1/3] Ollama already running"
else
  echo "[1/3] Starting Ollama..."
  ollama serve &>/tmp/anthos-ollama.log &
  OLLAMA_PID=$!
  sleep 2
fi

# ── API backend ──────────────────────────────────────────────────────────────
echo "[2/3] Starting API backend on http://127.0.0.1:8000 ..."
cd "$SCRIPT_DIR/backend"
uvicorn app.main:app --host 127.0.0.1 --port 8000 &>/tmp/anthos-api.log &
API_PID=$!
sleep 2

# ── Frontend ─────────────────────────────────────────────────────────────────
echo "[3/3] Starting frontend on http://localhost:3000 ..."
cd "$SCRIPT_DIR/frontend"
python3 -m http.server 3000 &>/tmp/anthos-frontend.log &
FRONTEND_PID=$!
sleep 1

# ── Open browser ─────────────────────────────────────────────────────────────
echo ""
echo "✓ Anthos Intelligence Platform is running"
echo "  → http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop all servers."
open http://localhost:3000 2>/dev/null || true

wait
