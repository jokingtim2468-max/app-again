#!/bin/sh
# Installs Greenhouse for the current user on Linux.
# Expects to run from the extracted release tarball, next to:
#   greenhouse        (the binary)
#   icon.png
#   install.sh        (this file)
#   uninstall.sh
# Idempotent: running it again replaces the previous install.
# Also removes an install of ReMouse Harvest (0.6.0 and earlier): its folder,
# its menu and desktop entries, and a copy of it that is still running.
# Settings and configs in ~/.config are not touched (the app moves them itself).
# Set GREENHOUSE_NO_LAUNCH=1 to install without starting the app.
set -eu

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
DATA_DIR="$HOME/.local/share/greenhouse"
OLD_DATA_DIR="$HOME/.local/share/remouse-harvest"
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || true)
if [ -z "$DESKTOP_DIR" ]; then
    DESKTOP_DIR="$HOME/Desktop"
fi
DESKTOP_FILE="greenhouse.desktop"
OLD_DESKTOP_FILE="remouse-harvest.desktop"

if [ ! -f "$SRC_DIR/greenhouse" ]; then
    echo "error: greenhouse binary not found in $SRC_DIR" >&2
    exit 1
fi

mkdir -p "$DATA_DIR" "$APPS_DIR" "$DESKTOP_DIR"

# Copy via a temp name and rename, so a running copy of the app is not overwritten in place.
cp "$SRC_DIR/greenhouse" "$DATA_DIR/greenhouse.new"
chmod 755 "$DATA_DIR/greenhouse.new"
mv -f "$DATA_DIR/greenhouse.new" "$DATA_DIR/greenhouse"
if [ -f "$SRC_DIR/icon.png" ]; then
    cp "$SRC_DIR/icon.png" "$DATA_DIR/icon.png"
fi

# Uninstaller: install.sh ships uninstall.sh as a template; fill in the desktop folder.
if [ -f "$SRC_DIR/uninstall.sh" ]; then
    sed "s|@DESKTOP_DIR@|$DESKTOP_DIR|g" "$SRC_DIR/uninstall.sh" > "$DATA_DIR/uninstall.sh.new"
    chmod 755 "$DATA_DIR/uninstall.sh.new"
    mv -f "$DATA_DIR/uninstall.sh.new" "$DATA_DIR/uninstall.sh"
else
    echo "warning: uninstall.sh not found next to install.sh; no uninstaller written" >&2
fi

cat > "$APPS_DIR/$DESKTOP_FILE" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Greenhouse
Comment=Automates resource harvesting routes
Exec="$DATA_DIR/greenhouse"
Icon=$DATA_DIR/icon.png
Terminal=false
Categories=Utility;Game;
DESKTOP
chmod 644 "$APPS_DIR/$DESKTOP_FILE"

# Desktop icon: same file, copied to the desktop.
cp "$APPS_DIR/$DESKTOP_FILE" "$DESKTOP_DIR/$DESKTOP_FILE"
chmod 755 "$DESKTOP_DIR/$DESKTOP_FILE"
if command -v gio >/dev/null 2>&1; then
    gio set "$DESKTOP_DIR/$DESKTOP_FILE" metadata::trusted true 2>/dev/null || true
fi

# The new files are in place. Now remove the ReMouse Harvest (0.6.0) install.
if command -v pkill >/dev/null 2>&1; then
    pkill -f "$OLD_DATA_DIR/remouse-harvest" 2>/dev/null || true
fi
rm -f "$APPS_DIR/$OLD_DESKTOP_FILE" "$DESKTOP_DIR/$OLD_DESKTOP_FILE"
rm -rf "$OLD_DATA_DIR"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" 2>/dev/null || true
fi

echo "Installed Greenhouse to $DATA_DIR"

if [ "${GREENHOUSE_NO_LAUNCH:-0}" = "1" ]; then
    echo "Skipping launch (GREENHOUSE_NO_LAUNCH=1)."
else
    nohup "$DATA_DIR/greenhouse" >/dev/null 2>&1 &
    echo "Started Greenhouse."
fi
