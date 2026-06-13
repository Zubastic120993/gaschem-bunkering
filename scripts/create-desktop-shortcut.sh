#!/bin/zsh
# Build ~/Desktop/Start Bunkering Monitor.app (macOS desktop launcher).
set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DESKTOP="${HOME}/Desktop"
APP_NAME="Start Bunkering Monitor"
APP_PATH="${DESKTOP}/${APP_NAME}.app"
COMMAND_PATH="${DESKTOP}/${APP_NAME}.command"
OPEN_WINDOW="${PROJECT_DIR}/scripts/open-app-window.sh"
BUNDLE_ID="com.gaschem.bunkering-monitor"
LOG_FILE="${HOME}/Library/Logs/Bunkering Monitor.log"

chmod +x "${PROJECT_DIR}/scripts/open-app-window.sh"
chmod +x "${PROJECT_DIR}/scripts/launch-desktop-app.sh"
chmod +x "${PROJECT_DIR}/scripts/generate-app-icon.py"

# Generate app icon (ROB Calculator style — navy panel, dual bunker tanks).
python3 "${PROJECT_DIR}/scripts/generate-app-icon.py"

# Remove stale / duplicate bundles (same bundle ID confuses macOS).
rm -rf "${DESKTOP}/Bunkering Monitor.app" "${APP_PATH}"

mkdir -p "${APP_PATH}/Contents/MacOS"
mkdir -p "${APP_PATH}/Contents/Resources"

ICON_PNG="${PROJECT_DIR}/app/static/icon-512.png"
ICON_PLIST=""
if [[ -f "${ICON_PNG}" ]] && command -v iconutil >/dev/null 2>&1 && command -v sips >/dev/null 2>&1; then
  ICONSET="${TMPDIR:-/tmp}/bunkering-icon.iconset"
  rm -rf "${ICONSET}"
  mkdir -p "${ICONSET}"
  for size in 16 32 128 256 512; do
    sips -z "${size}" "${size}" "${ICON_PNG}" --out "${ICONSET}/icon_${size}x${size}.png" >/dev/null 2>&1
    double=$((size * 2))
    sips -z "${double}" "${double}" "${ICON_PNG}" --out "${ICONSET}/icon_${size}x${size}@2x.png" >/dev/null 2>&1
  done
  iconutil -c icns "${ICONSET}" -o "${APP_PATH}/Contents/Resources/AppIcon.icns"
  rm -rf "${ICONSET}"
  ICON_PLIST=$'  <key>CFBundleIconFile</key>\n  <string>AppIcon</string>\n'
fi

cat > "${APP_PATH}/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>en</string>
  <key>CFBundleExecutable</key>
  <string>launcher</string>
  <key>CFBundleIdentifier</key>
  <string>${BUNDLE_ID}</string>
  <key>CFBundleName</key>
  <string>${APP_NAME}</string>
  <key>CFBundleDisplayName</key>
  <string>${APP_NAME}</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>1.1</string>
  <key>CFBundleVersion</key>
  <string>2</string>
  <key>LSMinimumSystemVersion</key>
  <string>10.13</string>
${ICON_PLIST}</dict>
</plist>
EOF

# Inline launcher (same pattern as ROB Calculator — no LSUIElement, no exec chain).
cat > "${APP_PATH}/Contents/MacOS/launcher" <<EOF
#!/bin/bash
PROJECT="${PROJECT_DIR}"
PYTHON="\${PROJECT}/.venv/bin/python"
OPEN_APP="${OPEN_WINDOW}"
LOG="${LOG_FILE}"
SUPPORT="\${HOME}/Library/Application Support/Bunkering Monitor"
PID_FILE="\${SUPPORT}/server.pid"

export PATH="/usr/local/bin:/opt/homebrew/bin:\${PATH}"

mkdir -p "\${SUPPORT}"

if [[ ! -x "\${PYTHON}" ]]; then
  osascript -e 'display alert "Bunkering Monitor" message "Missing virtualenv. Run in Terminal:\ncd \"${PROJECT_DIR}\"\npython3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"' as critical
  exit 1
fi

pick_port() {
  local p url
  for p in 5000 5001 5050; do
    url="http://127.0.0.1:\${p}"
    if curl -sf -o /dev/null "\${url}" 2>/dev/null; then
      echo "\${p}"
      return 0
    fi
    if ! lsof -nP -iTCP:"\${p}" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "\${p}"
      return 0
    fi
  done
  return 1
}

PORT=\$(pick_port) || {
  osascript -e 'display alert "Bunkering Monitor" message "Ports 5000, 5001, and 5050 are all in use."' as critical
  exit 1
}

URL="http://127.0.0.1:\${PORT}"
VERSION_FILE="\${SUPPORT}/code.version"
CURRENT_VER="\$(stat -f %m "\${PROJECT}/app/__init__.py" 2>/dev/null || echo 0)"
SAVED_VER=""
[[ -f "\${VERSION_FILE}" ]] && SAVED_VER="\$(cat "\${VERSION_FILE}")"

if [[ -f "\${PID_FILE}" ]] && [[ "\${SAVED_VER}" != "\${CURRENT_VER}" ]]; then
  kill "\$(cat "\${PID_FILE}")" 2>/dev/null || true
  sleep 0.4
fi

if curl -sf -o /dev/null "\${URL}" 2>/dev/null && [[ "\${SAVED_VER}" == "\${CURRENT_VER}" ]]; then
  "\${OPEN_APP}" "\${URL}"
  exit 0
fi

cd "\${PROJECT}" || exit 1
export BUNKERING_PORT="\${PORT}"
export BUNKERING_DESKTOP=1

echo "[\$(date '+%Y-%m-%d %H:%M:%S')] Starting server on \${URL}" >>"\${LOG}"
nohup "\${PYTHON}" run.py >>"\${LOG}" 2>&1 &
echo \$! >"\${PID_FILE}"
echo "\${CURRENT_VER}" >"\${VERSION_FILE}"

for _ in \$(seq 1 40); do
  if curl -sf -o /dev/null "\${URL}" 2>/dev/null; then
    "\${OPEN_APP}" "\${URL}"
    exit 0
  fi
  sleep 0.25
done

osascript -e 'display alert "Bunkering Monitor" message "Server did not start. Check log:\n${LOG_FILE}"' as critical
exit 1
EOF

chmod +x "${APP_PATH}/Contents/MacOS/launcher"
xattr -cr "${APP_PATH}" 2>/dev/null || true

cat > "${COMMAND_PATH}" <<EOF
#!/bin/zsh
exec "${PROJECT_DIR}/scripts/launch-desktop-app.sh"
EOF
chmod +x "${COMMAND_PATH}"

echo "Installed: ${APP_PATH}"
echo "Logs: ${LOG_FILE}"
echo ""
echo "If macOS blocked the app: right-click → Open → Open."
