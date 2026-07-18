#!/bin/bash
# Open URL in a standalone window. Reuse an existing bunkering Chrome window
# when possible (fast). Cold-start only when needed. A watchdog force-quits the
# dedicated profile after the window is closed.
set -e

URL="${1:?URL required}"
CHROME_PROFILE="${HOME}/Library/Application Support/Bunkering Monitor/Chrome"
WATCHDOG_PID_FILE="${HOME}/Library/Application Support/Bunkering Monitor/chrome-watchdog.pid"
CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

_has_bunkering_window() {
  osascript 2>/dev/null <<'APPLESCRIPT' || echo "no"
tell application "System Events"
  if not (exists process "Google Chrome") then return "no"
end tell
tell application "Google Chrome"
  repeat with w in (every window)
    try
      set tabUrl to (URL of active tab of w) as text
      if tabUrl contains "127.0.0.1:5001" or tabUrl contains "127.0.0.1:5000" or tabUrl contains "127.0.0.1:5050" then
        return "yes"
      end if
    end try
    try
      if (name of w as text) contains "Bunkering" then return "yes"
    end try
  end repeat
end tell
return "no"
APPLESCRIPT
}

_activate_bunkering_window() {
  osascript >/dev/null 2>&1 <<'APPLESCRIPT' || return 1
tell application "Google Chrome"
  activate
  repeat with w in (every window)
    try
      set tabUrl to (URL of active tab of w) as text
      if tabUrl contains "127.0.0.1:5001" or tabUrl contains "127.0.0.1:5000" or tabUrl contains "127.0.0.1:5050" then
        set index of w to 1
        return
      end if
    end try
    try
      if (name of w as text) contains "Bunkering" then
        set index of w to 1
        return
      end if
    end try
  end repeat
end tell
error "no window"
APPLESCRIPT
}

_kill_profile_chrome() {
  local pids
  pids="$(pgrep -f "user-data-dir=${CHROME_PROFILE}" 2>/dev/null || true)"
  [[ -z "${pids}" ]] && return 0
  # shellcheck disable=SC2086
  kill ${pids} 2>/dev/null || true
  sleep 0.2
  pids="$(pgrep -f "user-data-dir=${CHROME_PROFILE}" 2>/dev/null || true)"
  if [[ -n "${pids}" ]]; then
    # shellcheck disable=SC2086
    kill -9 ${pids} 2>/dev/null || true
  fi
}

_stop_watchdog() {
  if [[ -f "${WATCHDOG_PID_FILE}" ]]; then
    kill "$(cat "${WATCHDOG_PID_FILE}")" 2>/dev/null || true
    rm -f "${WATCHDOG_PID_FILE}"
  fi
}

_start_watchdog() {
  _stop_watchdog
  (
    seen=0
    for _ in $(seq 1 40); do
      if pgrep -f "user-data-dir=${CHROME_PROFILE}" >/dev/null 2>&1; then
        break
      fi
      sleep 0.25
    done
    while pgrep -f "user-data-dir=${CHROME_PROFILE}" >/dev/null 2>&1; do
      status="$(_has_bunkering_window | tr -d '[:space:]')"
      if [[ "${status}" == "yes" ]]; then
        seen=1
      elif [[ "${seen}" -eq 1 ]]; then
        _kill_profile_chrome
        rm -f "${WATCHDOG_PID_FILE}"
        exit 0
      fi
      sleep 0.75
    done
    rm -f "${WATCHDOG_PID_FILE}"
  ) >/dev/null 2>&1 &
  echo $! >"${WATCHDOG_PID_FILE}"
}

_prepare_chrome_profile() {
  # Only write prefs once (skip slow rewrite on every launch).
  local marker="${CHROME_PROFILE}/.bunkering-profile-ready"
  [[ -f "${marker}" ]] && return 0
  mkdir -p "${CHROME_PROFILE}/Default"
  python3 - "${CHROME_PROFILE}/Default/Preferences" "${CHROME_PROFILE}/Local State" <<'PY'
import json, sys
from pathlib import Path
prefs_path, local_state_path = map(Path, sys.argv[1:3])

def load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

prefs = load(prefs_path)
prefs["background_mode"] = {"enabled": False}
prefs.setdefault("browser", {})["background_mode"] = False
prefs_path.write_text(json.dumps(prefs, separators=(",", ":")), encoding="utf-8")
local_state = load(local_state_path)
local_state.setdefault("background_mode", {})["enabled"] = False
local_state_path.write_text(json.dumps(local_state, separators=(",", ":")), encoding="utf-8")
PY
  touch "${marker}"
}

_open_chrome() {
  [[ -x "${CHROME_BIN}" ]] || return 1

  # Fast path: window already open → just bring it to the front.
  if pgrep -f "user-data-dir=${CHROME_PROFILE}" >/dev/null 2>&1; then
    if [[ "$(_has_bunkering_window | tr -d '[:space:]')" == "yes" ]]; then
      _activate_bunkering_window && return 0
    fi
  fi

  _stop_watchdog
  _kill_profile_chrome
  _prepare_chrome_profile

  "${CHROME_BIN}" \
    --user-data-dir="${CHROME_PROFILE}" \
    --no-first-run \
    --no-default-browser-check \
    --disable-session-crashed-bubble \
    --disable-background-mode \
    --disable-background-networking \
    --disable-features=BackgroundMode \
    --app="${URL}" >/dev/null 2>&1 &

  _start_watchdog
  return 0
}

if _open_chrome; then
  exit 0
fi

if [[ -d "/Applications/Microsoft Edge.app" ]]; then
  open -na "Microsoft Edge" --args --app="${URL}"
  exit 0
fi

open "${URL}"
