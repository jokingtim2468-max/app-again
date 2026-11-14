#!/usr/bin/env bash
# Wrap dist/StretchRes.app (from PyInstaller) into a drag-to-Applications DMG.
# Output: dist-installer/StretchRes-mac.dmg
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP="$ROOT/dist/StretchRes.app"
OUT_DIR="$ROOT/dist-installer"
DMG="$OUT_DIR/StretchRes-mac.dmg"
VOLNAME="StretchRes"

if [[ ! -d "$APP" ]]; then
  echo "error: $APP not found; run PyInstaller with packaging/stretchres.spec first" >&2
  exit 1
fi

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
