#!/usr/bin/env bash
# Strecher per-user installer. Ships inside Strecher-linux.tar.gz next to the Strecher/ folder
# (which holds the Strecher binary and icon.png).
# Installs to ~/.local/share/strecher/app, adds an app-menu entry and a Desktop shortcut, then launches.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$HERE/Strecher"
if [[ ! -d "$SRC" ]]; then
  echo "error: Strecher/ not found next to install.sh" >&2
  exit 1
fi

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BASE="$DATA_HOME/strecher"
APP_DIR="$BASE/app"
BIN="$APP_DIR/Strecher"
APPS_DIR="$DATA_HOME/applications"
MENU_FILE="$APPS_DIR/strecher.desktop"

# Replace any previous install.
mkdir -p "$BASE"
rm -rf "$APP_DIR.new"
cp -a "$SRC" "$APP_DIR.new"
rm -rf "$APP_DIR"
mv "$APP_DIR.new" "$APP_DIR"
chmod +x "$BIN"

ICON="$APP_DIR/icon.png"

write_desktop_entry() {
  cat > "$1" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Strecher
Exec="$BIN"
Path=$APP_DIR
Icon=$ICON
Terminal=false
Categories=Utility;
StartupWMClass=Strecher
DESKTOP
  chmod 644 "$1"
}

mkdir -p "$APPS_DIR"
write_desktop_entry "$MENU_FILE"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

# Desktop shortcut: honour XDG user dirs, fall back to ~/Desktop.
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
if [[ -z "$DESKTOP_DIR" || "$DESKTOP_DIR" == "$HOME" ]]; then
  DESKTOP_DIR="$HOME/Desktop"
fi
mkdir -p "$DESKTOP_DIR"
DESKTOP_LINK="$DESKTOP_DIR/strecher.desktop"
write_desktop_entry "$DESKTOP_LINK"
chmod +x "$DESKTOP_LINK"
gio set "$DESKTOP_LINK" metadata::trusted true >/dev/null 2>&1 || true

# Uninstaller.
cat > "$BASE/uninstall.sh" <<'UNINSTALL'
#!/usr/bin/env bash
# Removes Strecher installed by install.sh.
set -euo pipefail
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BASE="$DATA_HOME/strecher"
# Stop Strecher and put back everything it changed (resolution, gamma, autostart).
pkill -x Strecher 2>/dev/null || true
sleep 1
"$BASE/app/Strecher" --restore-all >/dev/null 2>&1 || true
rm -rf "$BASE/app"
rm -f "$DATA_HOME/applications/strecher.desktop"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
if [[ -z "$DESKTOP_DIR" || "$DESKTOP_DIR" == "$HOME" ]]; then
  DESKTOP_DIR="$HOME/Desktop"
fi
rm -f "$DESKTOP_DIR/strecher.desktop" "$HOME/Desktop/strecher.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
rm -rf "$BASE/app"
rm -f "$BASE/uninstall.sh"
rmdir "$BASE" 2>/dev/null || true
echo "Strecher removed."
UNINSTALL
chmod +x "$BASE/uninstall.sh"

# Launch detached from this shell.
nohup "$BIN" >/dev/null 2>&1 &
disown || true

echo "Strecher installed to $APP_DIR"
echo "Uninstall with: $BASE/uninstall.sh"
