#!/bin/zsh
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_URL="http://127.0.0.1:8765"
if ! curl -fsS "$APP_URL/index.html" >/dev/null 2>&1; then
  nohup /usr/bin/python3 "$PROJECT_DIR/server.py" >/tmp/pig-annotator.log 2>&1 &
  for _ in {1..30}; do
    curl -fsS "$APP_URL/index.html" >/dev/null 2>&1 && break
    sleep 0.2
  done
fi
open -a "Google Chrome" "$APP_URL"
