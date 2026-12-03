#!/bin/sh
# Installs Greenhouse Admin for the current user on Linux.
# Expects to run from the extracted release tarball, next to:
#   greenhouse-admin  (the binary)
#   icon.png
#   install.sh        (this file)
#   uninstall.sh
# Idempotent: running it again replaces the previous install.
# Set GREENHOUSE_NO_LAUNCH=1 to install without starting the app.
set -eu

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
DATA_DIR="$HOME/.local/share/greenhouse-admin"
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || true)
if [ -z "$DESKTOP_DIR" ]; then
    DESKTOP_DIR="$HOME/Desktop"
fi
DESKTOP_FILE="greenhouse-admin.desktop"

if [ ! -f "$SRC_DIR/greenhouse-admin" ]; then
    echo "error: greenhouse-admin binary not found in $SRC_DIR" >&2
    exit 1
fi

mkdir -p "$DATA_DIR" "$APPS_DIR" "$DESKTOP_DIR"

# Copy via a temp name and rename, so a running copy of the app is not overwritten in place.
cp "$SRC_DIR/greenhouse-admin" "$DATA_DIR/greenhouse-admin.new"
chmod 755 "$DATA_DIR/greenhouse-admin.new"
mv -f "$DATA_DIR/greenhouse-admin.new" "$DATA_DIR/greenhouse-admin"
if [ -f "$SRC_DIR/icon.png" ]; then
    cp "$SRC_DIR/icon.png" "$DATA_DIR/icon.png"
fi

# Uninstaller: uninstall.sh ships as a template; fill in the desktop folder.
if [ -f "$SRC_DIR/uninstall.sh" ]; then
    sed "s|@DESKTOP_DIR@|$DESKTOP_DIR|g" "$SRC_DIR/uninstall.sh" > "$DATA_DIR/uninstall.sh.new"
    chmod 755 "$DATA_DIR/uninstall.sh.new"
    mv -f "$DATA_DIR/uninstall.sh.new" "$DATA_DIR/uninstall.sh"
else
    echo "warning: uninstall.sh not found next to install.sh; no uninstaller written" >&2
fi

# Menu entry and desktop icon: the same launcher file in both places.
cat > "$APPS_DIR/$DESKTOP_FILE" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Greenhouse Admin
Comment=Create, control and delete Greenhouse licence keys
Exec="$DATA_DIR/greenhouse-admin"
Icon=$DATA_DIR/icon.png
Terminal=false
Categories=Utility;
DESKTOP
chmod 644 "$APPS_DIR/$DESKTOP_FILE"

cp "$APPS_DIR/$DESKTOP_FILE" "$DESKTOP_DIR/$DESKTOP_FILE"
chmod 755 "$DESKTOP_DIR/$DESKTOP_FILE"
if command -v gio >/dev/null 2>&1; then
    gio set "$DESKTOP_DIR/$DESKTOP_FILE" metadata::trusted true 2>/dev/null || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" 2>/dev/null || true
fi

echo "Installed Greenhouse Admin to $DATA_DIR"

if [ "${GREENHOUSE_NO_LAUNCH:-0}" = "1" ]; then
    echo "Skipping launch (GREENHOUSE_NO_LAUNCH=1)."
else
    nohup "$DATA_DIR/greenhouse-admin" >/dev/null 2>&1 &
    echo "Started Greenhouse Admin."
fi
