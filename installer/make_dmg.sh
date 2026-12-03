#!/bin/sh
# Builds Greenhouse.app and a drag-to-Applications disk image.
# Usage: installer/make_dmg.sh <path-to-binary> <version> [output-dir]
# Must run on macOS (uses hdiutil; sips/iconutil/codesign are used when present).
set -eu

if [ "$#" -lt 2 ]; then
    echo "usage: $0 <binary> <version> [output-dir]" >&2
    exit 2
fi
BIN=$1
VERSION=$2
OUT_DIR=${3:-.}
HERE=$(cd "$(dirname "$0")" && pwd)
ICON_PNG="$HERE/../assets/icon.png"

if [ ! -f "$BIN" ]; then
    echo "error: binary not found: $BIN" >&2
    exit 1
fi
if ! command -v hdiutil >/dev/null 2>&1; then
    echo "error: hdiutil not found; run this on macOS" >&2
    exit 1
fi

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
APP="$WORK/Greenhouse.app"
STAGE="$WORK/stage"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" "$STAGE"

cp "$BIN" "$APP/Contents/MacOS/greenhouse"
chmod 755 "$APP/Contents/MacOS/greenhouse"

ICON_KEY=""
if [ -f "$ICON_PNG" ] && command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1; then
    ICONSET="$WORK/Greenhouse.iconset"
    mkdir -p "$ICONSET"
    for size in 16 32 128 256 512; do
        sips -z "$size" "$size" "$ICON_PNG" --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
        double=$((size * 2))
        sips -z "$double" "$double" "$ICON_PNG" --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
    done
    iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/Greenhouse.icns"
    ICON_KEY="    <key>CFBundleIconFile</key>
    <string>Greenhouse</string>"
else
    echo "warning: sips/iconutil missing or icon not found; app will have no icon" >&2
fi

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>Greenhouse</string>
    <key>CFBundleDisplayName</key>
    <string>Greenhouse</string>
    <key>CFBundleIdentifier</key>
    <string>com.remouse.harvest</string>
    <key>CFBundleExecutable</key>
    <string>greenhouse</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>$VERSION</string>
    <key>CFBundleVersion</key>
    <string>$VERSION</string>
    <key>LSMinimumSystemVersion</key>
    <string>11.0</string>
    <key>NSHighResolutionCapable</key>
    <true/>
$ICON_KEY
</dict>
</plist>
PLIST

# Ad-hoc signature so the bundle launches on Apple Silicon. Not notarized.
if command -v codesign >/dev/null 2>&1; then
    codesign --force --deep --sign - "$APP"
fi

cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"

mkdir -p "$OUT_DIR"
DMG="$OUT_DIR/greenhouse.dmg"
rm -f "$DMG"
hdiutil create -volname "Greenhouse $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
echo "Built $DMG"
