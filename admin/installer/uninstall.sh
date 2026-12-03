#!/bin/sh
# Removes the Greenhouse Admin program and its launchers. Settings and logs in
# ~/.config/greenhouse-admin are kept; delete that folder to remove them too.
# @DESKTOP_DIR@ is filled in by install.sh.
set -eu

DATA_DIR="$HOME/.local/share/greenhouse-admin"
rm -f "$HOME/.local/share/applications/greenhouse-admin.desktop"
rm -f "@DESKTOP_DIR@/greenhouse-admin.desktop"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
fi
rm -rf "$DATA_DIR"
echo "Greenhouse Admin has been removed. Settings and logs are kept in ~/.config/greenhouse-admin."
