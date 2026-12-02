#!/bin/sh
# GaitForge Linux installer: copies to ~/.local/share/gaitforge, adds menu + desktop entries, launches.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/gaitforge"
mkdir -p "$DEST" "$HOME/.local/share/applications"
pkill -x gaitforge 2>/dev/null || true
sleep 0.5
cp "$HERE/gaitforge" "$DEST/gaitforge"
cp "$HERE/icon.png" "$DEST/icon.png"
chmod +x "$DEST/gaitforge"
ENTRY="[Desktop Entry]
Type=Application
Name=GaitForge
Comment=Train ML brains to walk
Exec=\"$DEST/gaitforge\"
Icon=$DEST/icon.png
Terminal=false
Categories=Science;Education;"
printf '%s\n' "$ENTRY" > "$HOME/.local/share/applications/gaitforge.desktop"
DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$DESK" ]; then
  printf '%s\n' "$ENTRY" > "$DESK/gaitforge.desktop"
  chmod +x "$DESK/gaitforge.desktop"
  gio set "$DESK/gaitforge.desktop" metadata::trusted true 2>/dev/null || true
fi
cat > "$DEST/uninstall.sh" <<UN
#!/bin/sh
pkill -x gaitforge 2>/dev/null || true
rm -f "$HOME/.local/share/applications/gaitforge.desktop" "$DESK/gaitforge.desktop" "$HOME/.config/autostart/gaitforge.desktop"
rm -rf "$DEST"
echo "GaitForge removed. Your configs and brains in ~/.config/gaitforge were kept."
UN
chmod +x "$DEST/uninstall.sh"
echo "GaitForge installed to $DEST"
nohup "$DEST/gaitforge" >/dev/null 2>&1 &
