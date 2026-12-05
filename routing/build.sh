#!/bin/bash
# Builds the road graph for the PRIDE routing service from OpenStreetMap data.
#   bash build.sh            download the Karnataka extract (if missing) and build
#   bash build.sh --refresh  download a fresh extract first
# Karnataka covers all of Bengaluru. Needs about 3 GB of free memory for a few
# minutes and about 1.5 GB of disk. Run it again (monthly is plenty) to pick up map edits.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="$HERE/data"
BIN="$HERE/.venv/bin"
# The engine's own programs ship inside its Python package.
VBIN="$("$BIN/python" -m valhalla print_bin_path)"
PBF="$DATA/karnataka-latest.osm.pbf"
PBF_URL="https://download.openstreetmap.fr/extracts/asia/india/karnataka-latest.osm.pbf"
mkdir -p "$DATA"

if [ "${1:-}" = "--refresh" ] || [ ! -s "$PBF" ]; then
  echo "1/4 Downloading the Karnataka extract"
  curl -fL --retry 3 -o "$PBF.part" "$PBF_URL"
  mv "$PBF.part" "$PBF"
else
  echo "1/4 Using the extract already downloaded ($(du -h "$PBF" | cut -f1))"
fi

echo "2/4 Writing the engine settings"
rm -rf "$DATA/tiles.new" && mkdir -p "$DATA/tiles.new"
"$BIN/valhalla_build_config" \
  --mjolnir-tile-dir "$DATA/tiles.new" \
  --mjolnir-admin "$DATA/admins.sqlite" \
  --mjolnir-timezone "$DATA/timezones.sqlite" \
  --mjolnir-concurrency 2 \
  --service-limits-auto-max-distance 300000 \
  --service-limits-motor-scooter-max-distance 300000 \
  --service-limits-pedestrian-max-distance 50000 \
  --service-limits-bicycle-max-distance 150000 \
  > "$DATA/build.json"

echo "3/4 Building the admin areas (India drives on the left)"
rm -f "$DATA/admins.sqlite"
"$VBIN/valhalla_build_admins" -c "$DATA/build.json" "$PBF" || echo "   Admin areas could not be built; routing still works."

echo "4/4 Building the road graph (several minutes)"
"$VBIN/valhalla_build_tiles" -c "$DATA/build.json" "$PBF"

# Swap the new graph in, and write the settings the service reads.
rm -rf "$DATA/tiles.old"
[ -d "$DATA/tiles" ] && mv "$DATA/tiles" "$DATA/tiles.old"
mv "$DATA/tiles.new" "$DATA/tiles"
rm -rf "$DATA/tiles.old"
"$BIN/python" - "$DATA" <<'PY'
import json, sys
data = sys.argv[1]
cfg = json.load(open(f"{data}/build.json"))
m = cfg["mjolnir"]
m["tile_dir"] = f"{data}/tiles"
# No tar extracts are used; without these lines the engine logs an error at every start.
m.pop("tile_extract", None)
m.pop("traffic_extract", None)
json.dump(cfg, open(f"{data}/valhalla.json", "w"), indent=1)
PY
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$DATA/built_at.txt"
echo "Done: $(du -sh "$DATA/tiles" | cut -f1) of road graph in $DATA/tiles. Restart the routing service to load it."
