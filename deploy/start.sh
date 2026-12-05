#!/bin/sh
# Starts the PRIDE prototype API on the server if it isn't already running.
# Cron calls this at boot and every 5 minutes, so the API comes back on its own.
cd "$HOME/pride-api" || exit 1
[ -f .env ] && . ./.env            # DATABASE_URL=... when MariaDB is set up; SQLite otherwise
export DATABASE_URL TZ=Asia/Kolkata
if curl -fsS -m 5 http://127.0.0.1:8010/api/health >/dev/null 2>&1; then
  exit 0
fi
setsid nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8010 --workers 1 >> api.log 2>&1 < /dev/null &
