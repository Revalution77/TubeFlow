#!/usr/bin/env bash
set -e

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PY="$ROOT/.venv/bin/python"
APP="$ROOT/app/main.py"
REQS="$ROOT/app/requirements.txt"

if [ -x "$VENV_PY" ]; then
    exec "$VENV_PY" "$APP" "$@"
fi

echo "============================================================"
echo "  TubeFlow - First-Time Setup"
echo "============================================================"
echo ""

if ! command -v python3 >/dev/null 2>&1; then
    echo "[ERROR] python3 was not found on your system."
    echo "Install Python 3.10+ using your package manager or from:"
    echo "  https://www.python.org/downloads/"
    exit 1
fi

if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo "[ERROR] Python tkinter is missing."
    echo "Install it using one of the commands below, then run ./launch.sh again:"
    echo "  Ubuntu/Debian:  sudo apt install python3-tk"
    echo "  Fedora:         sudo dnf install python3-tkinter"
    echo "  Arch Linux:     sudo pacman -S tk"
    echo "  macOS (brew):   brew install python-tk"
    exit 1
fi

echo "Creating virtual environment and installing dependencies..."
python3 -m venv "$ROOT/.venv"
"$VENV_PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
"$VENV_PY" -m pip install -r "$REQS"

echo ""
echo "Setup complete! Launching TubeFlow..."
exec "$VENV_PY" "$APP" "$@"
