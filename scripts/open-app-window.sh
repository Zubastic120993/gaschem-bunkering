#!/bin/zsh
# Open URL in a standalone browser window (--app mode).
# Usage: open-app-window.sh http://127.0.0.1:5000
set -e

URL="${1:?URL required}"
CHROME_PROFILE="${HOME}/Library/Application Support/Bunkering Monitor/Chrome"

_open_chrome() {
  local chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  [[ -x "$chrome" ]] || return 1
  mkdir -p "${CHROME_PROFILE}"
  # Direct binary + dedicated profile (avoids bouncing the main Chrome dock icon).
  "$chrome" \
    --user-data-dir="${CHROME_PROFILE}" \
    --no-first-run \
    --no-default-browser-check \
    --disable-session-crashed-bubble \
    --app="${URL}" &
  return 0
}

_open_with_open() {
  local app_name=$1
  shift
  open -na "${app_name}" --args "$@" --app="${URL}"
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
