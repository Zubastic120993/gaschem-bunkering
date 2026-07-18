#!/bin/bash
# Desktop launcher: start Flask if needed, then open standalone browser window.
# Idempotent — re-open only adds a window; server keeps running in background.
set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OPEN_WINDOW="${PROJECT_DIR}/scripts/open-app-window.sh"
PYTHON="${PROJECT_DIR}/.venv/bin/python"
LOG_FILE="${HOME}/Library/Logs/Bunkering Monitor.log"
SUPPORT_DIR="${HOME}/Library/Application Support/Bunkering Monitor"
PID_FILE="${SUPPORT_DIR}/server.pid"
VERSION_FILE="${SUPPORT_DIR}/code.version"

mkdir -p "${SUPPORT_DIR}"

if [[ ! -x "${PYTHON}" ]]; then
  osascript -e 'display alert "Bunkering Monitor" message "Missing virtualenv. Run once in Terminal:\ncd \"'"${PROJECT_DIR}"'\"\npython3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"' 2>/dev/null || {
    echo "Missing virtualenv at ${PYTHON}"
    read -r '?Press Enter to close…'
  }
  exit 1
fi

chmod +x "${OPEN_WINDOW}" 2>/dev/null || true

_is_our_app() {
  # Prefer identity check over "any HTTP 200" (port 5000 is often AirPlay).
  local port=$1
  local body
  body="$(curl -sf --max-time 1 "http://127.0.0.1:${port}/" 2>/dev/null)" || return 1
  printf '%s' "${body}" | grep -qiE 'bunkering|gaschem'
}

_code_version() {
  find "${PROJECT_DIR}/app" "${PROJECT_DIR}/core" -name '*.py' -print0 2>/dev/null \
    | xargs -0 stat -f %m 2>/dev/null \
    | sort -n \
    | tail -1
}

_wait_port_free() {
  local port=$1
  local i
  for i in $(seq 1 20); do
    if ! lsof -nP -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.25
  done
  return 1
}

_stop_server() {
  local pid=""
  [[ -f "${PID_FILE}" ]] && pid="$(cat "${PID_FILE}" 2>/dev/null)"
  if [[ -n "${pid}" ]]; then
    kill "${pid}" 2>/dev/null || true
  fi
  # Also stop anything we started on known ports (stale PID files).
  local p
  for p in 5001 5050 5000; do
    if _is_our_app "${p}"; then
      lsof -nP -iTCP:"${p}" -sTCP:LISTEN -t 2>/dev/null | xargs kill 2>/dev/null || true
    fi
  done
  sleep 0.3
}

_pick_port() {
  local p
  # Prefer an already-running bunkering instance.
  for p in 5001 5050 5000; do
    if _is_our_app "${p}"; then
      echo "${p}"
      return 0
    fi
  done
  # Prefer free ports; try 5001 first (5000 is often taken by AirPlay Receiver).
  for p in 5001 5050 5000; do
    if ! lsof -nP -iTCP:"${p}" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "${p}"
      return 0
    fi
  done
  return 1
}

CURRENT_VER="$(_code_version)"
[[ -z "${CURRENT_VER}" ]] && CURRENT_VER=0
SAVED_VER=""
[[ -f "${VERSION_FILE}" ]] && SAVED_VER="$(cat "${VERSION_FILE}")"

# Restart when app/core Python changed since last launch.
NEED_RESTART=0
if [[ "${SAVED_VER}" != "${CURRENT_VER}" ]]; then
  NEED_RESTART=1
fi

if [[ "${NEED_RESTART}" -eq 1 ]]; then
  _stop_server
fi

PORT="$(_pick_port)" || {
  osascript -e 'display alert "Bunkering Monitor" message "Ports 5000, 5001, and 5050 are all in use."' 2>/dev/null || echo "No free port."
  exit 1
}

URL="http://127.0.0.1:${PORT}"

# Healthy server already running → just open a window.
if _is_our_app "${PORT}"; then
  echo "${CURRENT_VER}" >"${VERSION_FILE}"
  lsof -nP -iTCP:"${PORT}" -sTCP:LISTEN -t 2>/dev/null | head -1 >"${PID_FILE}" || true
  "${OPEN_WINDOW}" "${URL}"
  exit 0
fi

_wait_port_free "${PORT}" || {
  osascript -e 'display alert "Bunkering Monitor" message "Port '"${PORT}"' is busy. Close the other app or run:\nlsof -ti:'"${PORT}"' | xargs kill"' 2>/dev/null || true
  exit 1
}

cd "${PROJECT_DIR}"
export BUNKERING_PORT="${PORT}"
export BUNKERING_DESKTOP=1

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting server on ${URL}" >>"${LOG_FILE}"
nohup "${PYTHON}" run.py >>"${LOG_FILE}" 2>&1 &
echo $! >"${PID_FILE}"
echo "${CURRENT_VER}" >"${VERSION_FILE}"

for _ in $(seq 1 40); do
  if _is_our_app "${PORT}"; then
    "${OPEN_WINDOW}" "${URL}"
    exit 0
  fi
  # Bail early if the process already exited.
  if [[ -f "${PID_FILE}" ]] && ! kill -0 "$(cat "${PID_FILE}")" 2>/dev/null; then
    break
  fi
  sleep 0.25
done

osascript -e 'display alert "Bunkering Monitor" message "Server did not start in time. See log:\n'"${LOG_FILE}"'"' 2>/dev/null || echo "Server failed to start. Log: ${LOG_FILE}"
exit 1
