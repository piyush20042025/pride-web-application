#!/bin/bash
# Deploys the PRIDE routing service to istage: /home/istage/pride-routing, port 127.0.0.1:8002.
# The PRIDE v2 API passes /bbc-ma/pride/api/routing/* through to it.
#
#   bash deploy-istage-routing.sh             upload the code; build the road data if it is missing
#   bash deploy-istage-routing.sh --rebuild   also download fresh OpenStreetMap data and rebuild
#
# Nothing of the prototype (port 8010) or the v2 API (port 8011) is touched.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
HOST=istage@local.indevconsultancy.in
SSH=(ssh -i "$HOME/.ssh/indev_stage_ed25519" -p 2230 -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=4)
DIR=pride-routing
PORT=8002
REBUILD=""; [ "${1:-}" = "--rebuild" ] && REBUILD=1

echo "0/5 Checking port $PORT on the server (changes nothing)"
"${SSH[@]}" "$HOST" PORT="$PORT" bash -s <<'CHECK'
set -e
if curl -fsS -m 3 "http://127.0.0.1:$PORT/" >/dev/null 2>&1 || ss -ltn 2>/dev/null | grep -q ":$PORT "; then
  if ! pgrep -f "uvicorn service:app --host 127.0.0.1 --port $PORT" >/dev/null; then
    echo "  Something else is using port $PORT. Stopping."; exit 1
  fi
  echo "  the routing service is already running; it will be restarted"
else
  echo "  port $PORT is free"
fi
python3 -c "import sys; assert sys.version_info >= (3, 12), 'Python 3.12 or newer is needed'; print('  python', sys.version.split()[0])"
CHECK

echo "1/5 Uploading the service to ~/$DIR"
"${SSH[@]}" "$HOST" "mkdir -p ~/$DIR/data/basemap"
rsync -az -e "${SSH[*]}" --exclude .venv --exclude data --exclude __pycache__ --exclude routing.log "$ROOT/routing/" "$HOST:$DIR/"
rsync -az -e "${SSH[*]}" "$HERE/start-routing.sh" "$HOST:$DIR/start.sh"

echo "2/5 Installing the routing engine"
"${SSH[@]}" "$HOST" DIR="$DIR" bash -s <<'REMOTE'
set -euo pipefail
cd ~/"$DIR"
chmod +x start.sh
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -c "import valhalla; print('  valhalla', valhalla.__version__)"
REMOTE

echo "3/5 Road data (Karnataka, from OpenStreetMap)"
"${SSH[@]}" "$HOST" DIR="$DIR" REBUILD="$REBUILD" bash -s <<'REMOTE'
set -euo pipefail
cd ~/"$DIR"
if [ -n "$REBUILD" ]; then
  bash build.sh --refresh > data/build.log 2>&1
elif [ ! -s data/valhalla.json ]; then
  bash build.sh > data/build.log 2>&1
else
  echo "  already built on $(cat data/built_at.txt 2>/dev/null); use --rebuild for fresh data"; exit 0
fi
grep -E "^Done" data/build.log | sed 's/^/  /'
REMOTE

echo "4/5 Bengaluru map file"
if [ -s "$ROOT/routing/data/basemap/bengaluru.pmtiles" ]; then
  rsync -az -e "${SSH[*]}" "$ROOT/routing/data/basemap/" "$HOST:$DIR/data/basemap/"
  echo "  uploaded the map file made on this computer"
else
  "${SSH[@]}" "$HOST" "cd ~/$DIR && .venv/bin/python make_basemap.py | tail -1"
fi

echo "5/5 Starting the service and checking it"
"${SSH[@]}" "$HOST" DIR="$DIR" PORT="$PORT" bash -s <<'REMOTE'
set -euo pipefail
cd ~/"$DIR"
pkill -f "uvicorn service:app --host 127.0.0.1 --port $PORT" || true
sleep 1
./start.sh
# Restart at boot and every 5 minutes. Only this service's lines are replaced.
{ { crontab -l 2>/dev/null || true; } | { grep -v "$DIR/start.sh" || true; }
  echo "@reboot $HOME/$DIR/start.sh"
  echo "*/5 * * * * $HOME/$DIR/start.sh"; } | crontab -
sleep 4
curl -fsS "http://127.0.0.1:$PORT/health"; echo
curl -fsS -X POST "http://127.0.0.1:$PORT/route" -H 'Content-Type: application/json' \
  -d '{"start":{"lat":12.9105,"lng":77.588},"end":{"lat":12.9041,"lng":77.5795}}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print('  test route:', d['distanceM'], 'm,', round(d['durationS']/60,1), 'min,', len(d['steps']), 'steps')"
REMOTE
echo "Done. The v2 API reaches it at http://127.0.0.1:$PORT."
