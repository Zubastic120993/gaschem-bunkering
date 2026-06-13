#!/bin/zsh
# Back-compat alias for the desktop launcher.
exec "$(cd "$(dirname "$0")" && pwd)/launch-desktop-app.sh"
