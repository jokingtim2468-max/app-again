#!/usr/bin/env bash
# Installs Roulette Tracker for the current user (no root needed).
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/roulette-tracker"
APPS="$HOME/.local/share/applications"
DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
pkill -f "$DEST/roulette-tracker" 2>/dev/null || true
sleep 0.5
mkdir -p "$DEST" "$APPS" "$DESK"
cp "$SRC/roulette-tracker" "$SRC/rr-extract" "$SRC/icon.png" "$DEST/"
chmod +x "$DEST/roulette-tracker" "$DEST/rr-extract"
ENTRY="[Desktop Entry]
Type=Application
Name=Roulette Tracker
Exec=$DEST/roulette-tracker
Icon=$DEST/icon.png
Terminal=false
Categories=Utility;"
echo "$ENTRY" > "$APPS/roulette-tracker.desktop"
printf '[Desktop Entry]\nType=Application\nName=Roulette Number Extractor\nExec=%s/rr-extract\nIcon=%s/icon.png\nTerminal=false\nCategories=Utility;\n' "$DEST" "$DEST" > "$APPS/roulette-extractor.desktop"
echo "$ENTRY" > "$DESK/roulette-tracker.desktop"
chmod +x "$DESK/roulette-tracker.desktop"
gio set "$DESK/roulette-tracker.desktop" metadata::trusted true 2>/dev/null || true
cat > "$DEST/uninstall.sh" <<UN
#!/usr/bin/env bash
rm -rf "$DEST" "$APPS/roulette-tracker.desktop" "$APPS/roulette-extractor.desktop" "$DESK/roulette-tracker.desktop" "\$HOME/.config/autostart/roulette-tracker.desktop"
echo "Roulette Tracker removed. Your spin history is kept in ~/.config/roulette-tracker"
UN
chmod +x "$DEST/uninstall.sh"
echo "Installed to $DEST"
nohup "$DEST/roulette-tracker" >/dev/null 2>&1 &
