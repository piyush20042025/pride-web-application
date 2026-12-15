"""Cross-platform road-graph builder for PRIDE routing (Windows & Linux equivalent of build.sh).

Usage:
    .venv/Scripts/python.exe build.py            # download Karnataka OSM extract (if missing) and build
    .venv/Scripts/python.exe build.py --refresh  # force re-download of Karnataka OSM extract
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SCRIPTS = Path(sys.executable).resolve().parent
PBF = DATA / "karnataka-latest.osm.pbf"
PBF_URL = "https://download.openstreetmap.fr/extracts/asia/india/karnataka-latest.osm.pbf"


VBIN = Path(subprocess.check_output([sys.executable, "-m", "valhalla", "print_bin_path"], text=True).strip())
LIBS_DIR = VBIN.parent.parent / "pyvalhalla.libs"
RUN_ENV = os.environ.copy()
RUN_ENV["PATH"] = os.pathsep.join([str(LIBS_DIR), str(VBIN), RUN_ENV.get("PATH", "")])


def exe(name: str) -> str:
    for folder in (VBIN, SCRIPTS):
        for cand in (folder / f"{name}.exe", folder / name):
            if cand.exists():
                return str(cand)
    raise FileNotFoundError(f"Missing Valhalla binary: {name}")


def main():
    refresh = "--refresh" in sys.argv
    DATA.mkdir(parents=True, exist_ok=True)

    if refresh or not PBF.exists() or PBF.stat().st_size == 0:
        print(f"1/4 Downloading Karnataka OSM extract from {PBF_URL}...")
        part = PBF.with_suffix(".pbf.part")
        req = urllib.request.Request(PBF_URL, headers={"User-Agent": "pride-routing-builder/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f, length=1024 * 1024)
        part.replace(PBF)
    else:
        print(f"1/4 Using existing extract ({PBF.stat().st_size / (1024 * 1024):.1f} MB)")

    tiles_new = DATA / "tiles.new"
    shutil.rmtree(tiles_new, ignore_errors=True)
    tiles_new.mkdir(parents=True, exist_ok=True)

    print("2/4 Writing engine settings...")
    cfg_raw = subprocess.check_output(
        [
            exe("valhalla_build_config"),
            "--mjolnir-tile-dir", str(tiles_new),
            "--mjolnir-admin", str(DATA / "admins.sqlite"),
            "--mjolnir-timezone", str(DATA / "timezones.sqlite"),
            "--mjolnir-concurrency", "2",
            "--service-limits-auto-max-distance", "300000",
            "--service-limits-motor-scooter-max-distance", "300000",
            "--service-limits-pedestrian-max-distance", "50000",
            "--service-limits-bicycle-max-distance", "150000",
        ],
        text=True,
    )
    (DATA / "build.json").write_text(cfg_raw, encoding="utf-8")

    print("3/4 Building admin areas...")
    admins_db = DATA / "admins.sqlite"
    if admins_db.exists():
        admins_db.unlink()
    res_adm = subprocess.run([exe("valhalla_build_admins"), "-c", str(DATA / "build.json"), str(PBF)], env=RUN_ENV)
    if res_adm.returncode != 0:
        print("   Admin areas could not be built; routing still works.")

    print("4/4 Building road graph (this may take a few minutes)...")
    subprocess.run([exe("valhalla_build_tiles"), "-c", str(DATA / "build.json"), str(PBF)], env=RUN_ENV, check=True)

    tiles_dir = DATA / "tiles"
    tiles_old = DATA / "tiles.old"
    shutil.rmtree(tiles_old, ignore_errors=True)
    if tiles_dir.exists():
        tiles_dir.replace(tiles_old)
    tiles_new.replace(tiles_dir)
    shutil.rmtree(tiles_old, ignore_errors=True)

    cfg = json.loads((DATA / "build.json").read_text(encoding="utf-8"))
    m = cfg["mjolnir"]
    m["tile_dir"] = str(tiles_dir)
    m.pop("tile_extract", None)
    m.pop("traffic_extract", None)
    (DATA / "valhalla.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    (DATA / "built_at.txt").write_text(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), encoding="utf-8")
    print(f"Done: road graph built in {tiles_dir}. Start or restart routing/service.py.")


if __name__ == "__main__":
    main()
