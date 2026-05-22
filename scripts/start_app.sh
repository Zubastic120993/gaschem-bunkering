#!/bin/zsh
# Start Bunkering Monitor (Desktop shortcut / manual launch)
PROJECT_DIR="/Users/vladymyrzub/projects/gaschem-bunkering"
cd "$PROJECT_DIR" || {
  echo "Project not found: $PROJECT_DIR"
  read -r '?Press Enter to close…'
  exit 1
}

PYTHON="${PROJECT_DIR}/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo "Missing virtualenv. Run once in Terminal:"
  echo "  cd \"$PROJECT_DIR\""
  echo "  python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  read -r '?Press Enter to close…'
  exit 1
fi

export BUNKERING_DESKTOP=1
PORT=5000
for try_port in 5000 5001 5050; do
  if ! lsof -nP -iTCP:"${try_port}" -sTCP:LISTEN >/dev/null 2>&1; then
    PORT=${try_port}
    break
  fi
done
export BUNKERING_PORT="${PORT}"
URL="http://127.0.0.1:${PORT}"

echo "Starting Bunkering Monitor…"
echo "  $URL"
echo "Leave this window open. Press Ctrl+C to stop."

# Open browser once the server responds
(
  for i in {1..30}; do
    if curl -sf -o /dev/null "$URL" 2>/dev/null; then
      open "$URL"
      exit 0
    fi
    sleep 0.5
  done
  open "$URL"
) &

exec "$PYTHON" run.py
