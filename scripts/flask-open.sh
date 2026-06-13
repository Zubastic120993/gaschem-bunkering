#!/bin/zsh
# Dev helper: open Flask URL in standalone window when the dev server starts.
# Usage: BROWSER=./scripts/flask-open.sh flask --app run.py run
exec "$(cd "$(dirname "$0")" && pwd)/open-app-window.sh" "$@"
