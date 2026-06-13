#!/bin/zsh
# Back-compat alias — use create-desktop-shortcut.sh
exec "$(cd "$(dirname "$0")" && pwd)/create-desktop-shortcut.sh"
