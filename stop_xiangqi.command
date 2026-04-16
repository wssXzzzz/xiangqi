#!/bin/zsh

PORT="${1:-8000}"

if ! command -v lsof >/dev/null 2>&1; then
  echo "lsof not found. Unable to locate the running server."
  echo
  read -r "unused?Press Enter to close..."
  exit 1
fi

PIDS=("${(@f)$(lsof -t -iTCP:${PORT} -sTCP:LISTEN 2>/dev/null)}")

if [ "${#PIDS[@]}" -eq 0 ] || [ -z "${PIDS[1]}" ]; then
  echo "No listening Xiangqi server was found on port ${PORT}."
  echo
  read -r "unused?Press Enter to close..."
  exit 0
fi

echo "Stopping Xiangqi server on port ${PORT}..."
kill "${PIDS[@]}" 2>/dev/null
sleep 1

REMAINING=("${(@f)$(lsof -t -iTCP:${PORT} -sTCP:LISTEN 2>/dev/null)}")

if [ "${#REMAINING[@]}" -gt 0 ] && [ -n "${REMAINING[1]}" ]; then
  echo "The server is still running. Trying a force stop..."
  kill -9 "${REMAINING[@]}" 2>/dev/null
  sleep 1
fi

FINAL=("${(@f)$(lsof -t -iTCP:${PORT} -sTCP:LISTEN 2>/dev/null)}")

if [ "${#FINAL[@]}" -eq 0 ] || [ -z "${FINAL[1]}" ]; then
  echo "Xiangqi server stopped."
else
  echo "Unable to stop every process on port ${PORT}."
fi

echo
read -r "unused?Press Enter to close..."
