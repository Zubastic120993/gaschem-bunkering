#!/bin/zsh
# Start Bunkering Monitor (Desktop shortcut / manual launch)
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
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

CHROME_APP="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CHROME_DATA=""

cleanup() {
  if [[ -n "${SERVER_PID:-}" ]]; then
    kill "${SERVER_PID}" 2>/dev/null
    wait "${SERVER_PID}" 2>/dev/null
  fi
  if [[ -n "${CHROME_DATA}" && -d "${CHROME_DATA}" ]]; then
    rm -rf "${CHROME_DATA}"
  fi
}
trap cleanup EXIT INT TERM

echo "Starting Bunkering Monitor…"
echo "  ${URL}"
echo "Close the Chrome window when you are done — the server will stop automatically."

"${PYTHON}" run.py &
SERVER_PID=$!

for _ in {1..30}; do
  if curl -sf -o /dev/null "${URL}" 2>/dev/null; then
    break
  fi
  sleep 0.5
done

wait_for_chrome() {
  local data_dir=$1
  local pid=$2
  if kill -0 "${pid}" 2>/dev/null; then
    wait "${pid}"
  fi
  while pgrep -f "user-data-dir=${data_dir}" >/dev/null 2>&1; do
    sleep 0.5
  done
}

if [[ -x "${CHROME_APP}" ]]; then
  CHROME_DATA="$(mktemp -d "${TMPDIR:-/tmp}/bunkering-chrome.XXXXXX")"
  "${CHROME_APP}" \
    --user-data-dir="${CHROME_DATA}" \
    --no-first-run \
    --no-default-browser-check \
    --new-window \
    "${URL}" &
  CHROME_PID=$!
  wait_for_chrome "${CHROME_DATA}" "${CHROME_PID}"
else
  echo "Google Chrome not found — opening your default browser instead."
  echo "Press Enter here after you close the browser to stop the server."
  open "${URL}"
  read -r
fi

cleanup
trap - EXIT INT TERM

echo "Bunkering Monitor stopped."

if [[ "${BUNKERING_DESKTOP}" == "1" ]]; then
  osascript -e 'tell application "Terminal" to if (count of windows) > 0 then close front window' 2>/dev/null || true
fi
