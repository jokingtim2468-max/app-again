#!/bin/sh
# Removes Greenhouse for the current user.
# Template: install.sh replaces @DESKTOP_DIR@ with the real desktop folder.
set -u

DATA_DIR="$HOME/.local/share/greenhouse"
DESKTOP_DIR="@DESKTOP_DIR@"

if command -v pkill >/dev/null 2>&1; then
    pkill -f "$DATA_DIR/greenhouse" 2>/dev/null || true
fi

rm -f "$HOME/.local/share/applications/greenhouse.desktop"
rm -f "$DESKTOP_DIR/greenhouse.desktop"
rm -rf "$DATA_DIR"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
fi

echo "Greenhouse removed. Settings and configs in ~/.config/greenhouse were kept."
