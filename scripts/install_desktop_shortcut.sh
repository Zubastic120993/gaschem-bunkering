#!/bin/zsh
# Install "Start Bunkering Monitor" on the macOS Desktop
set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DESKTOP="${HOME}/Desktop"
APP_NAME="Start Bunkering Monitor"
APP_PATH="${DESKTOP}/${APP_NAME}.app"
COMMAND_PATH="${DESKTOP}/${APP_NAME}.command"
START_SCRIPT="${PROJECT_DIR}/scripts/start_app.sh"

mkdir -p "${APP_PATH}/Contents/MacOS"

cat > "${APP_PATH}/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key>
  <string>launch</string>
  <key>CFBundleIdentifier</key>
  <string>com.gaschem.bunkering-monitor</string>
  <key>CFBundleName</key>
  <string>${APP_NAME}</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0</string>
  <key>CFBundleVersion</key>
  <string>1</string>
  <key>LSMinimumSystemVersion</key>
  <string>10.13</string>
</dict>
</plist>
EOF

cat > "${APP_PATH}/Contents/MacOS/launch" <<EOF
#!/bin/zsh
open -a Terminal "${START_SCRIPT}"
EOF

chmod +x "${APP_PATH}/Contents/MacOS/launch"

cat > "${COMMAND_PATH}" <<EOF
#!/bin/zsh
exec "${START_SCRIPT}"
EOF

chmod +x "${COMMAND_PATH}" "${START_SCRIPT}"

echo "Installed:"
echo "  ${APP_PATH}"
echo "  ${COMMAND_PATH}"
echo ""
echo "Double-click either Desktop icon to start (no Cursor required)."
