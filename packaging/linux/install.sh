#!/usr/bin/env bash
# Installs QOL Overlay for the current user, then launches it.
# Run from the extracted archive folder: ./install.sh
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_NAME="QOL Overlay"
BIN_NAME="qol-overlay"
INSTALL_DIR="$HOME/.local/share/qol-overlay"
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_FILE_NAME="qol-overlay.desktop"

if [[ ! -f "$SRC_DIR/$BIN_NAME" ]]; then
  echo "error: $BIN_NAME not found next to install.sh" >&2
  exit 1
fi

echo "Installing $APP_NAME to $INSTALL_DIR"
mkdir -p "$INSTALL_DIR"
install -m 755 "$SRC_DIR/$BIN_NAME" "$INSTALL_DIR/$BIN_NAME"
rm -rf "$INSTALL_DIR/assets"
if [[ -d "$SRC_DIR/assets" ]]; then
  cp -R "$SRC_DIR/assets" "$INSTALL_DIR/assets"
fi

ICON_LINE=""
if [[ -f "$INSTALL_DIR/assets/icon.png" ]]; then
  ICON_LINE="Icon=$INSTALL_DIR/assets/icon.png"
fi

DESKTOP_CONTENT="[Desktop Entry]
Type=Application
Name=$APP_NAME
Comment=Quality-of-life overlay
Exec=$INSTALL_DIR/$BIN_NAME
Path=$INSTALL_DIR
Terminal=false
Categories=Utility;
$ICON_LINE"

mkdir -p "$APPS_DIR"
printf '%s\n' "$DESKTOP_CONTENT" > "$APPS_DIR/$DESKTOP_FILE_NAME"
chmod +x "$APPS_DIR/$DESKTOP_FILE_NAME"

if [[ -d "$HOME/Desktop" ]]; then
  printf '%s\n' "$DESKTOP_CONTENT" > "$HOME/Desktop/$DESKTOP_FILE_NAME"
  chmod +x "$HOME/Desktop/$DESKTOP_FILE_NAME"
  # GNOME refuses to launch untrusted desktop icons; mark it trusted if possible.
  gio set "$HOME/Desktop/$DESKTOP_FILE_NAME" metadata::trusted true 2>/dev/null || true
fi

update-desktop-database "$APPS_DIR" 2>/dev/null || true

echo "Launching $APP_NAME"
nohup "$INSTALL_DIR/$BIN_NAME" >/dev/null 2>&1 &
disown || true
echo "Done. You can also start it from your application menu."
