#!/bin/sh
# Starts the PRIDE routing service (port 8002) if it isn't already running.
# Cron calls this at boot and every 5 minutes.
cd "$HOME/pride-routing" || exit 1
if curl -fsS -m 5 http://127.0.0.1:8002/health >/dev/null 2>&1; then
  exit 0
fi
setsid nohup .venv/bin/uvicorn service:app --host 127.0.0.1 --port 8002 --workers 1 >> routing.log 2>&1 < /dev/null &
