#!/bin/bash
# Desktop launcher — optimised for the common case: server already running.
set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OPEN_WINDOW="${PROJECT_DIR}/scripts/open-app-window.sh"
PYTHON="${PROJECT_DIR}/.venv/bin/python"
LOG_FILE="${HOME}/Library/Logs/Bunkering Monitor.log"
SUPPORT_DIR="${HOME}/Library/Application Support/Bunkering Monitor"
PID_FILE="${SUPPORT_DIR}/server.pid"
VERSION_FILE="${SUPPORT_DIR}/code.version"

mkdir -p "${SUPPORT_DIR}"
chmod +x "${OPEN_WINDOW}" 2>/dev/null || true

if [[ ! -x "${PYTHON}" ]]; then
  osascript -e 'display alert "Bunkering Monitor" message "Missing virtualenv. Run once in Terminal:\ncd \"'"${PROJECT_DIR}"'\"\npython3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"' 2>/dev/null || true
  exit 1
fi

# Only attach to this app — not a random HTTP service on the port.
_ping() {
  local body
  body="$(curl -sf --max-time 0.2 "http://127.0.0.1:${1}/api/identify" 2>/dev/null)" || return 1
  [[ "${body}" == *"gaschem-bunkering"* ]]
}

# --- Fast path: server already up on a known port → open UI immediately ---
for PORT in 5001 5050 5000; do
  if _ping "${PORT}"; then
    exec "${OPEN_WINDOW}" "http://127.0.0.1:${PORT}"
  fi
done

# --- Slow path: start Flask, then open UI ---
CURRENT_VER="$(stat -f %m "${PROJECT_DIR}/app/__init__.py" 2>/dev/null || echo 0)"
SAVED_VER=""
[[ -f "${VERSION_FILE}" ]] && SAVED_VER="$(cat "${VERSION_FILE}")"

if [[ "${SAVED_VER}" != "${CURRENT_VER}" ]] && [[ -f "${PID_FILE}" ]]; then
  kill "$(cat "${PID_FILE}")" 2>/dev/null || true
  sleep 0.15
fi

PORT=""
for p in 5001 5050 5000; do
  if ! lsof -nP -iTCP:"${p}" -sTCP:LISTEN >/dev/null 2>&1; then
    PORT="${p}"
    break
  fi
done
if [[ -z "${PORT}" ]]; then
  osascript -e 'display alert "Bunkering Monitor" message "Ports 5000, 5001, and 5050 are all in use."' 2>/dev/null || true
  exit 1
fi

cd "${PROJECT_DIR}"
export BUNKERING_PORT="${PORT}"
export BUNKERING_DESKTOP=1

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting server on http://127.0.0.1:${PORT}" >>"${LOG_FILE}"
nohup "${PYTHON}" run.py >>"${LOG_FILE}" 2>&1 &
echo $! >"${PID_FILE}"
echo "${CURRENT_VER}" >"${VERSION_FILE}"

for _ in $(seq 1 50); do
  if _ping "${PORT}"; then
    exec "${OPEN_WINDOW}" "http://127.0.0.1:${PORT}"
  fi
  if ! kill -0 "$(cat "${PID_FILE}")" 2>/dev/null; then
    break
  fi
  sleep 0.1
done

osascript -e 'display alert "Bunkering Monitor" message "Server did not start in time. See log:\n'"${LOG_FILE}"'"' 2>/dev/null || true
exit 1
