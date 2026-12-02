#!/bin/sh
# Removes ReMouse Harvest for the current user.
# Template: install.sh replaces @DESKTOP_DIR@ with the real desktop folder.
set -u

DATA_DIR="$HOME/.local/share/remouse-harvest"
DESKTOP_DIR="@DESKTOP_DIR@"

if command -v pkill >/dev/null 2>&1; then
    pkill -f "$DATA_DIR/remouse-harvest" 2>/dev/null || true
fi

rm -f "$HOME/.local/share/applications/remouse-harvest.desktop"
rm -f "$DESKTOP_DIR/remouse-harvest.desktop"
rm -rf "$DATA_DIR"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
fi

echo "ReMouse Harvest removed. Config in ~/.config/remouse-harvest was kept."
