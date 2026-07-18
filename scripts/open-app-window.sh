#!/bin/bash
# Open URL in a standalone browser window (--app mode).
# Usage: open-app-window.sh http://127.0.0.1:5001
set -e

URL="${1:?URL required}"
CHROME_PROFILE="${HOME}/Library/Application Support/Bunkering Monitor/Chrome"

_kill_profile_chrome() {
  # Quit leftover Chrome from this app profile so relaunch always shows a window
  # and closing that window fully exits Chrome (no zombie "session").
  local pids
  pids="$(pgrep -f "user-data-dir=${CHROME_PROFILE}" 2>/dev/null || true)"
  if [[ -n "${pids}" ]]; then
    # shellcheck disable=SC2086
    kill ${pids} 2>/dev/null || true
    sleep 0.4
    # shellcheck disable=SC2086
    kill -9 ${pids} 2>/dev/null || true
  fi
}

_open_chrome() {
  local chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  [[ -x "${chrome}" ]] || return 1
  mkdir -p "${CHROME_PROFILE}"
  _kill_profile_chrome
  # Dedicated profile + --app = one window; closing it quits this Chrome instance.
  "${chrome}" \
    --user-data-dir="${CHROME_PROFILE}" \
    --no-first-run \
    --no-default-browser-check \
    --disable-session-crashed-bubble \
    --new-window \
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
