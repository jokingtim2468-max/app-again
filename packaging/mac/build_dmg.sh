#!/usr/bin/env bash
# Build dist/Strecher.app from the cargo release binary, then wrap it into a
# drag-to-Applications DMG. Output: dist-installer/Strecher-mac.dmg
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

APP="$ROOT/dist/Strecher.app"
OUT_DIR="$ROOT/dist-installer"
DMG="$OUT_DIR/Strecher-mac.dmg"
VOLNAME="Strecher"

cargo build --release

BIN="$ROOT/target/release/Strecher"
if [[ ! -f "$BIN" ]]; then
  echo "error: $BIN not found after cargo build --release" >&2
  exit 1
fi

VERSION="$(python3 -c "import json; print(json.load(open('version.json', encoding='utf-8'))['version'])")"

# Assemble the bundle by hand.
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN" "$APP/Contents/MacOS/Strecher"
chmod +x "$APP/Contents/MacOS/Strecher"
cp "$ROOT/assets/icon.icns" "$APP/Contents/Resources/icon.icns"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key>
  <string>Strecher</string>
  <key>CFBundleIdentifier</key>
  <string>com.jokingtim.strecher</string>
  <key>CFBundleName</key>
  <string>Strecher</string>
  <key>CFBundleDisplayName</key>
  <string>Strecher</string>
  <key>CFBundleIconFile</key>
  <string>icon</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>$VERSION</string>
  <key>CFBundleVersion</key>
  <string>$VERSION</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>LSMinimumSystemVersion</key>
  <string>11.0</string>
</dict>
</plist>
PLIST

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"

mkdir -p "$OUT_DIR"
rm -f "$DMG"
hdiutil create \
  -volname "$VOLNAME" \
  -srcfolder "$STAGE" \
  -ov \
  -format UDZO \
  "$DMG"

echo "built $DMG"
