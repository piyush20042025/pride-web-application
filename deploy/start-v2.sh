#!/bin/sh
# Starts the PRIDE v2 API (port 8011) if it isn't already running.
# Cron calls this at boot and every 5 minutes. The prototype (port 8010) has its own start script.
cd "$HOME/pride-v2-api" || exit 1
export TZ=Asia/Kolkata               # app/db.py reads .env (DATABASE_URL, JWT settings) itself
if curl -fsS -m 5 http://127.0.0.1:8011/api/health >/dev/null 2>&1; then
  exit 0
fi
setsid nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8011 --workers 1 >> api.log 2>&1 < /dev/null &
