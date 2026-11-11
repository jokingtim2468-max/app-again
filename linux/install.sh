#!/usr/bin/env bash
# Installs Callout Master for the current user (no sudo): app in ~/.local/share/CalloutMaster,
# command `callout-master`, a menu entry, and start-on-login (remove the autostart file to stop it).
set -eu
src="$(cd "$(dirname "$0")" && pwd)"
app="$HOME/.local/share/CalloutMaster"
mkdir -p "$app" "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.config/autostart"
cp -a "$src/." "$app/"
chmod +x "$app/callout-master" "$app/engine/callout-engine"
ln -sf "$app/callout-master" "$HOME/.local/bin/callout-master"
desktop="[Desktop Entry]
Type=Application
Name=Callout Master
Comment=Meme coin callouts and paper trading
Exec=$app/callout-master
Icon=$app/icon.png
Terminal=false
Categories=Finance;"
printf '%s\n' "$desktop" > "$HOME/.local/share/applications/callout-master.desktop"
printf '%s\n' "$desktop" > "$HOME/.config/autostart/callout-master.desktop"
echo "Installed. Start it from your app menu or run: callout-master"
