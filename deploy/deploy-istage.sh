#!/bin/bash
# Deploys the PRIDE connected prototype to istage.
#   API (FastAPI)  -> /home/istage/pride-api   (outside the web root), port 127.0.0.1:8010
#   Web MIS        -> /var/www/html/istage.indevconsultancy.com/new/bbc-ma/prototype/
#   URL            -> https://istage.indevconsultancy.com/bbc-ma/prototype/
# Safe to run again: it keeps the existing data unless you pass --reset-data.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
HOST=istage@local.indevconsultancy.in
SSH=(ssh -i "$HOME/.ssh/indev_stage_ed25519" -p 2230 -o BatchMode=yes)
WEBDIR=/var/www/html/istage.indevconsultancy.com/new/bbc-ma/prototype
RESET=""; [ "${1:-}" = "--reset-data" ] && RESET=1

echo "1/5 Building the web MIS for /bbc-ma/prototype/"
(cd "$ROOT/web" && rm -rf dist && BASE=/bbc-ma/prototype/ npx vite build >/dev/null)

echo "2/5 Uploading the API to ~/pride-api"
rsync -az --delete -e "${SSH[*]}" \
  --exclude .venv --exclude pride.db --exclude uploads --exclude documents --exclude __pycache__ --exclude .env --exclude .jwt_secret --exclude api.log \
  "$ROOT/backend/" "$HOST:pride-api/"
rsync -az -e "${SSH[*]}" "$HERE/start.sh" "$HOST:pride-api/start.sh"

echo "3/5 Installing packages, loading sample data, starting the API"
"${SSH[@]}" "$HOST" RESET="$RESET" bash -s <<'REMOTE'
set -euo pipefail
cd ~/pride-api
chmod +x start.sh
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
[ -f .env ] && . ./.env && export DATABASE_URL
if [ -n "$RESET" ] || { [ -z "${DATABASE_URL:-}" ] && [ ! -f pride.db ]; }; then
  TZ=Asia/Kolkata .venv/bin/python -m app.seed --reset
fi
# Add new tables, columns and sample content; existing data is kept.
TZ=Asia/Kolkata .venv/bin/python -m app.upgrade
# Restart so the new code is loaded.
pkill -f "uvicorn app.main:app --host 127.0.0.1 --port 8010" || true
sleep 1
./start.sh
# Keep it running: start at boot, and check every 5 minutes.
# (crontab -l fails when there are no entries yet, and grep -v fails on empty input; neither is an error here.)
{ { crontab -l 2>/dev/null || true; } | { grep -v pride-api/start.sh || true; }
  echo "@reboot $HOME/pride-api/start.sh"
  echo "*/5 * * * * $HOME/pride-api/start.sh"; } | crontab -
sleep 3
curl -fsS http://127.0.0.1:8010/api/health && echo
REMOTE

echo "4/5 Uploading the web MIS"
"${SSH[@]}" "$HOST" "mkdir -p $WEBDIR"
rsync -az --delete -e "${SSH[*]}" "$ROOT/web/dist/" "$HOST:$WEBDIR/"
rsync -az -e "${SSH[*]}" "$HERE/htaccess" "$HOST:$WEBDIR/.htaccess"

echo "5/5 Checking the live site"
curl -fsS -o /dev/null -w "  page    %{http_code}\n" https://istage.indevconsultancy.com/bbc-ma/prototype/
curl -fsS -w "\n" https://istage.indevconsultancy.com/bbc-ma/prototype/api/health
echo "Done: https://istage.indevconsultancy.com/bbc-ma/prototype/"
