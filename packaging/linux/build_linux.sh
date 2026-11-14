#!/usr/bin/env bash
# Build the Linux tarball: dist-installer/Strecher-linux.tar.gz
# Contents (top level): Strecher/ (binary + icon.png) and install.sh.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

cargo build --release

BIN="$ROOT/target/release/Strecher"
if [[ ! -f "$BIN" ]]; then
  echo "error: $BIN not produced by cargo build --release" >&2
  exit 1
fi

STAGE="$ROOT/dist/linux-stage"
rm -rf "$STAGE"
mkdir -p "$STAGE/Strecher"
cp "$BIN" "$STAGE/Strecher/Strecher"
chmod +x "$STAGE/Strecher/Strecher"
cp assets/icon.png "$STAGE/Strecher/icon.png"
cp packaging/linux/install.sh "$STAGE/install.sh"
chmod +x "$STAGE/install.sh"

mkdir -p dist-installer
tar -C "$STAGE" -czf dist-installer/Strecher-linux.tar.gz Strecher install.sh
echo "built dist-installer/Strecher-linux.tar.gz"
