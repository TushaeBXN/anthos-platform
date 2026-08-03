#!/bin/bash
# Anthos Intelligence Platform — start / restart script

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Kill any stale servers ────────────────────────────────────────────────────
for PORT in 8000 3000; do
  PIDS=$(lsof -ti :$PORT 2>/dev/null || true)
  if [ -n "$PIDS" ]; then
    echo "Stopping port $PORT (pid $PIDS)..."
    kill $PIDS 2>/dev/null || true
  fi
done
sleep 1

# ── Ollama ────────────────────────────────────────────────────────────────────
if pgrep -x ollama >/dev/null 2>&1; then
  echo "[1/3] Ollama already running"
else
  echo "[1/3] Starting Ollama..."
  ollama serve &>/tmp/anthos-ollama.log &
  sleep 2
fi

# ── API backend ───────────────────────────────────────────────────────────────
echo "[2/3] Starting API backend  → http://127.0.0.1:8000"
cd "$SCRIPT_DIR/backend"
uvicorn app.main:app --host 127.0.0.1 --port 8000 &>/tmp/anthos-api.log &
API_PID=$!
sleep 2

# ── Frontend ──────────────────────────────────────────────────────────────────
echo "[3/3] Starting frontend     → http://localhost:3000"
cd "$SCRIPT_DIR/frontend"
python3 -m http.server 3000 &>/tmp/anthos-frontend.log &
FRONTEND_PID=$!
sleep 1

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo "✓  Anthos Intelligence Platform is running"
echo "   → http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop."
open http://localhost:3000 2>/dev/null || true

# Keep terminal alive; Ctrl+C shuts everything down
trap "echo ''; echo 'Shutting down...'; kill $API_PID $FRONTEND_PID 2>/dev/null; exit 0" INT TERM
wait $API_PID $FRONTEND_PID
