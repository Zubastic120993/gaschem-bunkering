#!/bin/zsh
# Desktop launcher: start Flask if needed, then open standalone browser window.
# Idempotent — re-open only adds a window; server keeps running in background.
set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OPEN_WINDOW="${PROJECT_DIR}/scripts/open-app-window.sh"
PYTHON="${PROJECT_DIR}/.venv/bin/python"
LOG_FILE="${HOME}/Library/Logs/Bunkering Monitor.log"
SUPPORT_DIR="${HOME}/Library/Application Support/Bunkering Monitor"
PID_FILE="${SUPPORT_DIR}/server.pid"

mkdir -p "${SUPPORT_DIR}"

if [[ ! -x "${PYTHON}" ]]; then
  osascript -e 'display alert "Bunkering Monitor" message "Missing virtualenv. Run once in Terminal:\ncd \"'"${PROJECT_DIR}"'\"\npython3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"' 2>/dev/null || {
    echo "Missing virtualenv at ${PYTHON}"
    read -r '?Press Enter to close…'
  }
  exit 1
fi

chmod +x "${OPEN_WINDOW}" 2>/dev/null || true

_pick_port() {
  local p url
  for p in 5000 5001 5050; do
    url="http://127.0.0.1:${p}"
    if curl -sf -o /dev/null "${url}" 2>/dev/null; then
      echo "${p}"
      return 0
    fi
    if ! lsof -nP -iTCP:"${p}" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "${p}"
      return 0
    fi
  done
  return 1
}

PORT="$(_pick_port)" || {
  osascript -e 'display alert "Bunkering Monitor" message "Ports 5000, 5001, and 5050 are all in use."' 2>/dev/null || echo "No free port."
  exit 1
}

URL="http://127.0.0.1:${PORT}"
VERSION_FILE="${SUPPORT_DIR}/code.version"
_code_version() {
  find "${PROJECT_DIR}/app" "${PROJECT_DIR}/core" -name '*.py' -print0 2>/dev/null \
    | xargs -0 stat -f %m 2>/dev/null \
    | sort -n \
    | tail -1
}
CURRENT_VER="$(_code_version)"
[[ -z "${CURRENT_VER}" ]] && CURRENT_VER=0
SAVED_VER=""
[[ -f "${VERSION_FILE}" ]] && SAVED_VER="$(cat "${VERSION_FILE}")"

# Restart server when Python/templates config changed since last launch.
if [[ -f "${PID_FILE}" ]] && [[ "${SAVED_VER}" != "${CURRENT_VER}" ]]; then
  kill "$(cat "${PID_FILE}")" 2>/dev/null || true
  sleep 0.4
fi

# Server already up (same code version) → open window only.
if curl -sf -o /dev/null "${URL}" 2>/dev/null && [[ "${SAVED_VER}" == "${CURRENT_VER}" ]]; then
  "${OPEN_WINDOW}" "${URL}"
  exit 0
fi

cd "${PROJECT_DIR}"
export BUNKERING_PORT="${PORT}"
export BUNKERING_DESKTOP=1

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting server on ${URL}" >>"${LOG_FILE}"
nohup "${PYTHON}" run.py >>"${LOG_FILE}" 2>&1 &
echo $! >"${PID_FILE}"
echo "${CURRENT_VER}" >"${VERSION_FILE}"

for _ in {1..40}; do
  if curl -sf -o /dev/null "${URL}" 2>/dev/null; then
    "${OPEN_WINDOW}" "${URL}"
    exit 0
  fi
  sleep 0.25
done

osascript -e 'display alert "Bunkering Monitor" message "Server did not start in time. See log:\n'"${LOG_FILE}"'"' 2>/dev/null || echo "Server failed to start. Log: ${LOG_FILE}"
exit 1
