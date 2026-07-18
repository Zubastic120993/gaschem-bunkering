#!/bin/bash
# Open the bunkering UI in a Chrome App window using the *normal* Chrome
# profile (already warm if Chrome is running). Much faster than a separate
# user-data-dir cold start.
set -e

URL="${1:?URL required}"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

_activate_existing() {
  osascript >/dev/null 2>&1 <<APPLESCRIPT || return 1
tell application "Google Chrome"
  if not (it is running) then error "not running"
  repeat with w in (every window)
    try
      set tabUrl to (URL of active tab of w) as text
      if tabUrl starts with "http://127.0.0.1:500" or tabUrl starts with "http://127.0.0.1:505" then
        set index of w to 1
        activate
        return
      end if
    end try
  end repeat
  error "no window"
end tell
APPLESCRIPT
}

# Fast path: focus an already-open bunkering window.
if pgrep -x "Google Chrome" >/dev/null 2>&1; then
  if _activate_existing; then
    exit 0
  fi
fi

if [[ -x "${CHROME}" ]]; then
  # Reuses the running Chrome process when possible (no second profile).
  "${CHROME}" --app="${URL}" >/dev/null 2>&1 &
  exit 0
fi

if [[ -d "/Applications/Microsoft Edge.app" ]]; then
  open -na "Microsoft Edge" --args --app="${URL}"
  exit 0
fi

open "${URL}"
