#!/bin/bash
# Deploys PRIDE v2 to istage, beside the prototype and separate from it.
#   API (FastAPI)  -> /home/istage/pride-v2-api   port 127.0.0.1:8011, MariaDB database pride_v2
#   Web MIS        -> /var/www/html/istage.indevconsultancy.com/new/bbc-ma/pride/
#   URL            -> https://istage.indevconsultancy.com/bbc-ma/pride/
# The prototype (~/pride-api, port 8010, /bbc-ma/prototype/) is never touched.
#
#   bash deploy-istage-v2.sh                 deploy, keeping the data
#   bash deploy-istage-v2.sh --reset-data    deploy and reload the sample data
#
# Database: MariaDB when ~/pride-v2-api/.env on the server holds DATABASE_URL
# (see DEPLOY-V2.md); until then, its own SQLite file ~/pride-v2-api/pride.db.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
HOST=istage@local.indevconsultancy.in
SSH=(ssh -i "$HOME/.ssh/indev_stage_ed25519" -p 2230 -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=4)
API_DIR=pride-v2-api            # under /home/istage
PORT=8011
BASE=/bbc-ma/pride/
WEBDIR=/var/www/html/istage.indevconsultancy.com/new/bbc-ma/pride
URL=https://istage.indevconsultancy.com/bbc-ma/pride/
APK="$ROOT/../PRIDE-App-v3.0.apk"   # built for this URL (see DEPLOY-V2.md)
OLD_APK=PRIDE-Partner-App-v2.2.apk   # the link testers already have: it gives the current app too
RESET=""; [ "${1:-}" = "--reset-data" ] && RESET=1

# Guard rails: never point at the prototype's folder, API or port.
[ "$API_DIR" != "pride-api" ] && [ "$PORT" != "8010" ] && [ "${WEBDIR##*/}" != "prototype" ] || { echo "Refusing: this would touch the prototype."; exit 1; }

echo "0/5 Checking the server is ready (changes nothing)"
"${SSH[@]}" "$HOST" API_DIR="$API_DIR" PORT="$PORT" bash -s <<'CHECK'
set -e
if grep -qs '^DATABASE_URL=' ~/"$API_DIR"/.env; then
  echo "  database: the one in ~/$API_DIR/.env"
else
  echo "  database: SQLite file ~/$API_DIR/pride.db (no DATABASE_URL in ~/$API_DIR/.env yet)"
fi
if curl -fsS -m 3 "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 && ! pgrep -f "uvicorn app.main:app --host 127.0.0.1 --port $PORT" >/dev/null; then
  echo "  Something else is answering on port $PORT. Stopping."; exit 1
fi
echo "  ok"
CHECK
[ -f "$APK" ] || { echo "Build the v2 partner app first: $APK is missing (see DEPLOY-V2.md)."; exit 1; }

echo "1/5 Building the web MIS for $BASE"
(cd "$ROOT/web" && rm -rf dist && BASE="$BASE" npx vite build >/dev/null)
# Only the v2 partner app goes in this site's downloads.
rm -f "$ROOT/web/dist/downloads/"*.apk
mkdir -p "$ROOT/web/dist/downloads" && cp "$APK" "$ROOT/web/dist/downloads/"

echo "2/5 Uploading the API to ~/$API_DIR"
"${SSH[@]}" "$HOST" "mkdir -p ~/$API_DIR"
rsync -az --delete -e "${SSH[*]}" \
  --exclude .venv --exclude pride.db --exclude uploads --exclude documents --exclude __pycache__ \
  --exclude .env --exclude .jwt_secret --exclude api.log --exclude tests \
  "$ROOT/backend/" "$HOST:$API_DIR/"
rsync -az -e "${SSH[*]}" "$HERE/start-v2.sh" "$HOST:$API_DIR/start.sh"

echo "3/5 Installing packages, loading data, starting the API on port $PORT"
"${SSH[@]}" "$HOST" RESET="$RESET" API_DIR="$API_DIR" PORT="$PORT" bash -s <<'REMOTE'
set -euo pipefail
cd ~/"$API_DIR"
chmod +x start.sh
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
# app/db.py reads .env itself; nothing here needs the password.
HAS_DATA=$(.venv/bin/python -c "from sqlalchemy import inspect; from app.db import engine; print(int(inspect(engine).has_table('zone')))")
if [ -n "$RESET" ] || [ "$HAS_DATA" = "0" ]; then
  TZ=Asia/Kolkata .venv/bin/python -m app.seed --reset
fi
TZ=Asia/Kolkata .venv/bin/python -m app.upgrade
pkill -f "uvicorn app.main:app --host 127.0.0.1 --port $PORT" || true
sleep 1
./start.sh
# Restart at boot and every 5 minutes. Only this copy's lines are replaced.
{ { crontab -l 2>/dev/null || true; } | { grep -v "$API_DIR/start.sh" || true; }
  echo "@reboot $HOME/$API_DIR/start.sh"
  echo "*/5 * * * * $HOME/$API_DIR/start.sh"; } | crontab -
sleep 3
curl -fsS "http://127.0.0.1:$PORT/api/health" && echo
REMOTE

echo "4/5 Uploading the web MIS to $WEBDIR"
"${SSH[@]}" "$HOST" "mkdir -p $WEBDIR"
# source/ holds the published source-code bundle; the deploy leaves it alone.
rsync -az --delete --exclude /source/ --exclude "/downloads/$OLD_APK" -e "${SSH[*]}" "$ROOT/web/dist/" "$HOST:$WEBDIR/"
rsync -az -e "${SSH[*]}" "$HERE/htaccess-v2" "$HOST:$WEBDIR/.htaccess"
"${SSH[@]}" "$HOST" "cp -p $WEBDIR/downloads/${APK##*/} $WEBDIR/downloads/$OLD_APK"

echo "5/5 Checking the live site"
curl -fsS -o /dev/null -w "  page    %{http_code}\n" "$URL"
curl -fsS -w "\n" "${URL}api/health"
curl -fsS -o /dev/null -w "  prototype still %{http_code}\n" https://istage.indevconsultancy.com/bbc-ma/prototype/
echo "Done: $URL"
