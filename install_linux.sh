#!/usr/bin/env bash
# Installs NeverMiss for the current user on Linux.
#   - venv:      ~/.nevermiss/venv
#   - app copy:  ~/.nevermiss/app
#   - launcher:  ~/.nevermiss/nevermiss
#   - desktop:   ~/.local/share/applications/nevermiss.desktop
#   - command:   ~/.local/bin/nevermiss
# Run from the repository root:  ./install_linux.sh

set -euo pipefail

APP_NAME="NeverMiss"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="$HOME/.nevermiss"
VENV_DIR="$INSTALL_DIR/venv"
APP_DIR="$INSTALL_DIR/app"
LAUNCHER="$INSTALL_DIR/nevermiss"
DESKTOP_FILE="$HOME/.local/share/applications/nevermiss.desktop"
BIN_LINK="$HOME/.local/bin/nevermiss"

info() { printf '==> %s\n' "$*"; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# 1. Find a Python 3.10+ interpreter.
info "Checking for Python 3.10+"
PYTHON=""
for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
            PYTHON="$candidate"
            break
        fi
    fi
done
[ -n "$PYTHON" ] || die "Python 3.10 or newer is required. Install it (e.g. sudo apt install python3 python3-venv) and re-run."
info "Using $("$PYTHON" --version) ($(command -v "$PYTHON"))"

# 2. Create the virtual environment.
info "Creating virtual environment in $VENV_DIR"
mkdir -p "$INSTALL_DIR"
if ! "$PYTHON" -m venv "$VENV_DIR"; then
    die "Could not create a venv. On Debian/Ubuntu install: sudo apt install python3-venv"
fi

# 3. Copy the application source (without .git and caches) so the install
#    does not depend on the repository staying in place. An existing
#    config.json (the user's profiles) is kept across reinstalls.
info "Copying application files to $APP_DIR"
KEEP_CONFIG=""
if [ -f "$APP_DIR/config.json" ]; then
    KEEP_CONFIG="$(mktemp)"
    cp "$APP_DIR/config.json" "$KEEP_CONFIG"
fi
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR"
tar -C "$SRC_DIR" --exclude=.git --exclude=__pycache__ --exclude=dist --exclude=build -cf - . \
    | tar -C "$APP_DIR" -xf -
if [ -n "$KEEP_CONFIG" ]; then
    cp "$KEEP_CONFIG" "$APP_DIR/config.json"
    rm -f "$KEEP_CONFIG"
    info "Kept existing config.json"
fi

# 4. Install Python requirements.
info "Installing requirements"
"$VENV_DIR/bin/python" -m pip install --upgrade pip
"$VENV_DIR/bin/python" -m pip install -r "$SRC_DIR/requirements.txt"

# 5. Launcher script (runs the app with the venv interpreter).
info "Writing launcher $LAUNCHER"
cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
cd "$APP_DIR" && exec "$VENV_DIR/bin/python" main.py "\$@"
EOF
chmod +x "$LAUNCHER"

# 6. Desktop shortcut.
info "Creating desktop shortcut $DESKTOP_FILE"
mkdir -p "$(dirname "$DESKTOP_FILE")"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=$APP_NAME
Comment=Vision-driven HUD overlay
Exec=$LAUNCHER --show
Icon=$APP_DIR/assets/nevermiss.png
Terminal=false
Categories=Game;Utility;
EOF
chmod 644 "$DESKTOP_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi

# 6b. Desktop shortcut on actual Desktop folder.
if [ -d "$HOME/Desktop" ]; then
    cp "$DESKTOP_FILE" "$HOME/Desktop/$APP_NAME.desktop"
    chmod +x "$HOME/Desktop/$APP_NAME.desktop"
    info "Desktop icon placed on ~/Desktop"
fi

# 7. Command-line symlink.
info "Linking $BIN_LINK"
mkdir -p "$HOME/.local/bin"
ln -sfn "$LAUNCHER" "$BIN_LINK"
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) printf 'Note: %s is not on your PATH. Add it to run "nevermiss" from a shell.\n' "$HOME/.local/bin" ;;
esac

# 8. Done.
printf '\n%s installed successfully.\n' "$APP_NAME"
printf 'Start it with:  nevermiss   (or from your application menu)\n'
printf 'Note: QtWebEngine needs system libraries such as libnss3, libxcomposite1,\n'
printf 'libxdamage1, libxrandr2, libxkbcommon0 and libxcb-cursor0 on some distros.\n'
