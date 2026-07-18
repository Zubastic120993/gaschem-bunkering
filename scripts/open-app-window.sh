#!/bin/bash
# Open URL in a standalone window. For Chrome, use a dedicated profile and a
# watchdog that force-quits that profile when the app window is closed
# (Chrome otherwise stays in the Dock / background).
set -e

URL="${1:?URL required}"
CHROME_PROFILE="${HOME}/Library/Application Support/Bunkering Monitor/Chrome"
WATCHDOG_PID_FILE="${HOME}/Library/Application Support/Bunkering Monitor/chrome-watchdog.pid"

_has_bunkering_window() {
  osascript 2>/dev/null <<'APPLESCRIPT' || return 1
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
      set wname to (name of w) as text
      if wname contains "Bunkering" then return "yes"
    end try
  end repeat
end tell
return "no"
APPLESCRIPT
}

_kill_profile_chrome() {
  local pids
  pids="$(pgrep -f "user-data-dir=${CHROME_PROFILE}" 2>/dev/null || true)"
  if [[ -z "${pids}" ]]; then
    return 0
  fi
  # shellcheck disable=SC2086
  kill ${pids} 2>/dev/null || true
  sleep 0.4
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
    # Wait for the window to appear (up to ~15s), then quit Chrome when it goes away.
    for _ in $(seq 1 30); do
      if pgrep -f "user-data-dir=${CHROME_PROFILE}" >/dev/null 2>&1; then
        break
      fi
      sleep 0.5
    done
    while pgrep -f "user-data-dir=${CHROME_PROFILE}" >/dev/null 2>&1; do
      status="$(_has_bunkering_window | tr -d '[:space:]')"
      if [[ "${status}" == "yes" ]]; then
        seen=1
      elif [[ "${seen}" -eq 1 ]]; then
        # Window was open and is now gone — force-quit this profile only.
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
  mkdir -p "${CHROME_PROFILE}/Default"
  local prefs="${CHROME_PROFILE}/Default/Preferences"
  local local_state="${CHROME_PROFILE}/Local State"
  python3 - "${prefs}" "${local_state}" <<'PY'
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
}

_open_chrome() {
  local chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  [[ -x "${chrome}" ]] || return 1

  _stop_watchdog
  _kill_profile_chrome
  _prepare_chrome_profile
  sleep 0.2

  "${chrome}" \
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

_open_with_open() {
  local app_name=$1
  open -na "${app_name}" --args --app="${URL}"
}

if _open_chrome; then
  exit 0
fi

if [[ -d "/Applications/Microsoft Edge.app" ]]; then
  _open_with_open "Microsoft Edge"
  exit 0
fi

if [[ -d "/Applications/Chromium.app" ]]; then
  _open_with_open "Chromium"
  exit 0
fi

if [[ -d "/Applications/Brave Browser.app" ]]; then
  _open_with_open "Brave Browser"
  exit 0
fi

# Last resort: default browser tab (no separate Chrome profile).
open "${URL}"
