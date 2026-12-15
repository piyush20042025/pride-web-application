r"""Reproducible setup script for the PRIDE routing service.

Creates required directories, downloads and validates the Karnataka OSM PBF
extract if missing, builds the Valhalla road graph (preserving valid existing
data), and builds the Bengaluru PMTiles basemap (preserving valid existing data).

Usage (Windows PowerShell, from routing/):
    .\.venv\Scripts\python.exe setup.py            # idempotent setup (preserves valid data)
    .\.venv\Scripts\python.exe setup.py --refresh  # re-download extract & rebuild all
"""
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
BASEMAP_DIR = DATA / "basemap"
PBF = DATA / "karnataka-latest.osm.pbf"
PBF_URL = "https://download.openstreetmap.fr/extracts/asia/india/karnataka-latest.osm.pbf"
MIN_PBF_BYTES = 50 * 1024 * 1024  # Karnataka extract is ~129 MB
PMTILES = BASEMAP_DIR / "bengaluru.pmtiles"
MIN_PMTILES_BYTES = 1 * 1024 * 1024


def is_valid_pbf(path: Path) -> bool:
    """Verify file exists, meets minimum size, and contains an OSMHeader blob."""
    if not path.is_file() or path.stat().st_size < MIN_PBF_BYTES:
        return False
    with path.open("rb") as f:
        head = f.read(64)
    return b"OSMHeader" in head


def is_valid_graph(data_dir: Path) -> bool:
    """Verify valhalla.json and at least one .gph tile exist."""
    cfg_path = data_dir / "valhalla.json"
    tiles_dir = data_dir / "tiles"
    if not cfg_path.is_file() or not tiles_dir.is_dir():
        return False
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except ValueError:
        return False
    tile_dir = Path((cfg.get("mjolnir") or {}).get("tile_dir", ""))
    if not tile_dir.is_dir():
        return False
    return any(tile_dir.rglob("*.gph"))


def is_valid_pmtiles(path: Path) -> bool:
    """Verify PMTiles file exists, meets minimum size, and has PMTiles magic header."""
    if not path.is_file() or path.stat().st_size < MIN_PMTILES_BYTES:
        return False
    with path.open("rb") as f:
        return f.read(7) == b"PMTiles"


def download_pbf() -> None:
    print(f"Downloading Karnataka OSM PBF extract from {PBF_URL}...")
    part = PBF.with_suffix(".pbf.part")
    req = urllib.request.Request(PBF_URL, headers={"User-Agent": "pride-routing-setup/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r, part.open("wb") as f:
        shutil.copyfileobj(r, f, length=1024 * 1024)
    if not is_valid_pbf(part):
        part.unlink(missing_ok=True)
        raise RuntimeError("Downloaded PBF failed validation (too small or missing OSMHeader).")
    part.replace(PBF)
    print(f"Validated PBF: {PBF} ({PBF.stat().st_size / (1024 * 1024):.1f} MB)")


def main() -> None:
    refresh = "--refresh" in sys.argv
    DATA.mkdir(parents=True, exist_ok=True)
    BASEMAP_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Karnataka OSM PBF extract
    if refresh or not is_valid_pbf(PBF):
        download_pbf()
    else:
        print(f"[OK] Preserving existing valid PBF ({PBF.stat().st_size / (1024 * 1024):.1f} MB)")

    # 2. Valhalla road graph
    if refresh or not is_valid_graph(DATA):
        print("Building Valhalla road graph...")
        subprocess.run([sys.executable, str(HERE / "build.py")], check=True)
        if not is_valid_graph(DATA):
            raise RuntimeError("Valhalla road graph validation failed after build.")
    else:
        print("[OK] Preserving existing valid Valhalla road graph in routing/data/tiles")

    # 3. Bengaluru PMTiles basemap
    if refresh or not is_valid_pmtiles(PMTILES):
        print("Building Bengaluru PMTiles basemap...")
        subprocess.run([sys.executable, str(HERE / "make_basemap.py")], check=True)
        if not is_valid_pmtiles(PMTILES):
            raise RuntimeError("PMTiles basemap validation failed after build.")
    else:
        print(f"[OK] Preserving existing valid PMTiles basemap ({PMTILES.stat().st_size / (1024 * 1024):.1f} MB)")

    print("Routing setup complete. Start with: uvicorn service:app --host 0.0.0.0 --port 8002")


if __name__ == "__main__":
    main()
