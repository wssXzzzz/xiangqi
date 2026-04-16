#!/bin/zsh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${1:-8000}"
HOST="0.0.0.0"

cd "$SCRIPT_DIR" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found. Please install Python 3 first."
  echo
  read -r "unused?Press Enter to close..."
  exit 1
fi

echo "Starting Xiangqi server..."
echo "Local:  http://127.0.0.1:${PORT}"
echo "LAN:    http://<your-ip>:${PORT}"
echo

python3 server.py --host "$HOST" --port "$PORT"

echo
read -r "unused?Server stopped. Press Enter to close..."
