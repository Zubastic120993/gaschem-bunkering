#!/bin/bash
# Open URL in a standalone browser window (--app mode).
# Usage: open-app-window.sh http://127.0.0.1:5001
set -e

URL="${1:?URL required}"
CHROME_PROFILE="${HOME}/Library/Application Support/Bunkering Monitor/Chrome"

_close_bunkering_windows() {
  # Close only bunkering app windows; leave the user's main Chrome alone.
  osascript >/dev/null 2>&1 <<'APPLESCRIPT' || true
tell application "Google Chrome"
  if not (it is running) then return
  repeat with w in (every window)
    try
      set tabUrl to URL of active tab of w
      if tabUrl contains "127.0.0.1:5001" or tabUrl contains "127.0.0.1:5000" or tabUrl contains "127.0.0.1:5050" then
        close w
      end if
    end try
  end repeat
end tell
APPLESCRIPT
}

_kill_profile_chrome() {
  _close_bunkering_windows
  sleep 0.3
  # Kill leftover processes for this profile only (main + helpers).
  local pids
  pids="$(pgrep -f "user-data-dir=${CHROME_PROFILE}" 2>/dev/null || true)"
  if [[ -z "${pids}" ]]; then
    return 0
  fi
  # shellcheck disable=SC2086
  kill ${pids} 2>/dev/null || true
  sleep 0.5
  pids="$(pgrep -f "user-data-dir=${CHROME_PROFILE}" 2>/dev/null || true)"
  if [[ -n "${pids}" ]]; then
    # shellcheck disable=SC2086
    kill -9 ${pids} 2>/dev/null || true
    sleep 0.2
  fi
}

_prepare_chrome_profile() {
  # Stop Chrome staying alive after the last window is closed (macOS default).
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
browser = prefs.setdefault("browser", {})
browser["background_mode"] = False
# Avoid restore / crash bubbles that keep a session around.
session = prefs.setdefault("session", {})
session["restore_on_startup"] = 5  # open new tab page — unused in --app, harmless
prefs_path.write_text(json.dumps(prefs, separators=(",", ":")), encoding="utf-8")

local_state = load(local_state_path)
bg = local_state.setdefault("background_mode", {})
bg["enabled"] = False
local_state_path.write_text(json.dumps(local_state, separators=(",", ":")), encoding="utf-8")
PY
}

_open_chrome() {
  local chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  [[ -x "${chrome}" ]] || return 1

  _kill_profile_chrome
  _prepare_chrome_profile

  # --disable-background-mode: process should exit when the app window closes.
  "${chrome}" \
    --user-data-dir="${CHROME_PROFILE}" \
    --no-first-run \
    --no-default-browser-check \
    --disable-session-crashed-bubble \
    --disable-background-mode \
    --disable-background-networking \
    --disable-features=BackgroundMode \
    --app="${URL}" >/dev/null 2>&1 &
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

if [[ -d "/Applications/Firefox.app" ]]; then
  open -a Firefox --args -new-window "${URL}"
  exit 0
fi

open -n "${URL}"
