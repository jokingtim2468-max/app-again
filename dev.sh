#!/usr/bin/env bash
# Quick dev launcher for NeverMiss.
# Usage:  ./dev.sh [--show] [--no-vision] [-v]
set -e
cd "$(dirname "$0")"

if [ ! -d "venv" ]; then
    echo "[dev] Creating venv..."
    python3 -m venv venv
fi

source venv/bin/activate

if ! python -c "import PyQt6" 2>/dev/null; then
    echo "[dev] Installing dependencies..."
    pip install -q -r requirements.txt
fi

echo "[dev] Starting NeverMiss..."
exec python main.py --no-update -v "$@"
