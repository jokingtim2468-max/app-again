#!/usr/bin/env bash
# Build the Linux tarball: dist-installer/StretchRes-linux.tar.gz
# Contents (top level): StretchRes/ (PyInstaller onedir) and install.sh.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ ! -f assets/icon.png ]]; then
  python3 tools/make_icons.py
fi

python3 -m PyInstaller packaging/stretchres.spec --noconfirm --distpath dist --workpath build

if [[ ! -d dist/StretchRes ]]; then
  echo "error: dist/StretchRes not produced by PyInstaller" >&2
  exit 1
fi

cp packaging/linux/install.sh dist/install.sh
chmod +x dist/install.sh

mkdir -p dist-installer
tar -C dist -czf dist-installer/StretchRes-linux.tar.gz StretchRes install.sh
echo "built dist-installer/StretchRes-linux.tar.gz"
