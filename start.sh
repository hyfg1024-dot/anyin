#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [ ! -f "bin/anyin-cal" ]; then
  echo "首次运行，先编译日历桥接..."
  mkdir -p bin
  swiftc -O native/anyin_cal.swift -o bin/anyin-cal -framework EventKit -framework Foundation
fi

PORT="${PORT:-8765}"
URL="http://127.0.0.1:${PORT}"

(sleep 1 && open "$URL") &
exec python3 web/server.py --port "$PORT" "$@"
