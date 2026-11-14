#!/usr/bin/env bash
# Packages target/release/qol-overlay, assets/ and install.sh into
# dist/qol-overlay-linux-x86_64.tar.gz. Run `cargo build --release` first.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

BIN_NAME="qol-overlay"
DIST_DIR="$REPO_ROOT/dist"
STAGE_ROOT="$DIST_DIR/linux-stage"
PKG_DIR="$STAGE_ROOT/$BIN_NAME"
ARCHIVE="$DIST_DIR/$BIN_NAME-linux-x86_64.tar.gz"

BIN_PATH="$REPO_ROOT/target/release/$BIN_NAME"
if [[ ! -f "$BIN_PATH" ]]; then
  echo "error: $BIN_PATH not found. Run 'cargo build --release' first." >&2
  exit 1
fi

rm -rf "$STAGE_ROOT"
mkdir -p "$PKG_DIR"

cp "$BIN_PATH" "$PKG_DIR/$BIN_NAME"
chmod +x "$PKG_DIR/$BIN_NAME"

if [[ -d "$REPO_ROOT/assets" ]]; then
  cp -R "$REPO_ROOT/assets" "$PKG_DIR/assets"
fi

cp "$REPO_ROOT/packaging/linux/install.sh" "$PKG_DIR/install.sh"
chmod +x "$PKG_DIR/install.sh"

mkdir -p "$DIST_DIR"
rm -f "$ARCHIVE"
tar -C "$STAGE_ROOT" -czf "$ARCHIVE" "$BIN_NAME"

rm -rf "$STAGE_ROOT"
echo "Wrote $ARCHIVE"
