#!/usr/bin/env bash
# Builds "QOL Overlay.app" from target/release/qol-overlay and packages it
# into dist/QOL-Overlay.dmg with an /Applications symlink for drag-to-install.
#
# Run from anywhere after `cargo build --release`. Requires macOS (hdiutil, sips).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

APP_NAME="QOL Overlay"
BIN_NAME="qol-overlay"
BUNDLE_ID="com.qol.overlay"
DIST_DIR="$REPO_ROOT/dist"
STAGE_DIR="$DIST_DIR/macos-stage"
APP_DIR="$STAGE_DIR/$APP_NAME.app"
DMG_PATH="$DIST_DIR/QOL-Overlay.dmg"

BIN_PATH="$REPO_ROOT/target/release/$BIN_NAME"
ICON_ICNS="$REPO_ROOT/assets/icon.icns"

if [[ ! -f "$BIN_PATH" ]]; then
  echo "error: $BIN_PATH not found. Run 'cargo build --release' first." >&2
  exit 1
fi

VERSION="${APP_VERSION:-}"
if [[ -z "$VERSION" ]]; then
  VERSION="$(grep -m1 '^version' "$REPO_ROOT/Cargo.toml" | sed -E 's/.*"([^"]+)".*/\1/')"
fi
echo "Packaging $APP_NAME $VERSION"

rm -rf "$STAGE_DIR"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"

cp "$BIN_PATH" "$APP_DIR/Contents/MacOS/$BIN_NAME"
chmod +x "$APP_DIR/Contents/MacOS/$BIN_NAME"

if [[ -d "$REPO_ROOT/assets" ]]; then
  cp -R "$REPO_ROOT/assets" "$APP_DIR/Contents/Resources/assets"
fi

ICON_KEYS=""
if [[ -f "$ICON_ICNS" ]]; then
  cp "$ICON_ICNS" "$APP_DIR/Contents/Resources/icon.icns"
  ICON_KEYS="    <key>CFBundleIconFile</key>
    <string>icon</string>"
fi

cat > "$APP_DIR/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>$APP_NAME</string>
    <key>CFBundleDisplayName</key>
    <string>$APP_NAME</string>
    <key>CFBundleIdentifier</key>
    <string>$BUNDLE_ID</string>
    <key>CFBundleExecutable</key>
    <string>$BIN_NAME</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>$VERSION</string>
    <key>CFBundleVersion</key>
    <string>$VERSION</string>
$ICON_KEYS
    <key>LSMinimumSystemVersion</key>
    <string>11.0</string>
    <key>LSUIElement</key>
    <false/>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSAppleEventsUsageDescription</key>
    <string>QOL Overlay reads now-playing info from Spotify and Music.</string>
</dict>
</plist>
PLIST

# Ad-hoc signature so the bundle is internally consistent. This is not a
# Developer ID signature, so Gatekeeper still asks users to confirm on first launch.
codesign --force --deep --sign - "$APP_DIR"

# Drag-to-Applications layout: app bundle plus an /Applications symlink.
ln -s /Applications "$STAGE_DIR/Applications"

mkdir -p "$DIST_DIR"
rm -f "$DMG_PATH"
hdiutil create \
  -volname "$APP_NAME $VERSION" \
  -srcfolder "$STAGE_DIR" \
  -ov \
  -format UDZO \
  "$DMG_PATH"

echo "Wrote $DMG_PATH"
