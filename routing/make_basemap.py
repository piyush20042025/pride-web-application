"""Cuts a Bengaluru basemap out of the free Protomaps world map (OpenStreetMap data).

    .venv/bin/python make_basemap.py            # the newest daily build
    .venv/bin/python make_basemap.py 20261121   # a named build

It reads only the parts of the world file that cover Bengaluru (HTTP range requests),
and writes data/basemap/bengaluru.pmtiles: one file, about 40 MB, that the web MIS and
the mobile app can draw without any map service. Run it again now and then for map edits.
"""
import gzip
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from pmtiles.tile import Compression, deserialize_directory, deserialize_header, find_tile, zxy_to_tileid
from pmtiles.writer import write

# Bengaluru and its outskirts: west, south, east, north.
BBOX = (77.35, 12.75, 77.85, 13.20)
OUT = Path(__file__).resolve().parent / "data" / "basemap" / "bengaluru.pmtiles"
UA = {"User-Agent": "pride-basemap-extract/1.0 (BBC Media Action PRIDE, Bengaluru)"}


def pick_build(name=None):
    names = [name] if name else [(date.today() - timedelta(days=d)).strftime("%Y%m%d") for d in range(0, 8)]
    for n in names:
        url = f"https://build.protomaps.com/{n}.pmtiles"
        try:
            req = urllib.request.Request(url, headers={**UA, "Range": "bytes=0-126"})
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status in (200, 206):
                    return n, url
        except Exception:
            continue
    raise SystemExit("No recent Protomaps build could be reached.")


def main():
    build, url = pick_build(sys.argv[1] if len(sys.argv) > 1 else None)
    print("Using Protomaps build", build)

    def fetch(offset, length):
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, headers={**UA, "Range": f"bytes={offset}-{offset + length - 1}"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    return r.read()
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(1 + attempt)

    header = deserialize_header(fetch(0, 127))

    @lru_cache(maxsize=4096)
    def directory(offset, length):
        return deserialize_directory(fetch(offset, length))

    def locate(tile_id):
        off, ln = header["root_offset"], header["root_length"]
        for _ in range(4):
            e = find_tile(directory(off, ln), tile_id)
            if not e:
                return None
            if e.run_length == 0:      # points at a leaf directory
                off, ln = header["leaf_directory_offset"] + e.offset, e.length
            else:
                return header["tile_data_offset"] + e.offset, e.length
        return None

    import math

    def tile_xy(lon, lat, z):
        n = 2 ** z
        x = int((lon + 180) / 360 * n)
        y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
        return min(n - 1, max(0, x)), min(n - 1, max(0, y))

    w, s, e, n = BBOX
    wanted = []
    for z in range(header["min_zoom"], header["max_zoom"] + 1):
        x0, y0 = tile_xy(w, n, z)
        x1, y1 = tile_xy(e, s, z)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                wanted.append(zxy_to_tileid(z, x, y))
    wanted.sort()
    print(len(wanted), "tiles cover Bengaluru at zooms", header["min_zoom"], "to", header["max_zoom"])

    places = {}
    for i, tid in enumerate(wanted):
        loc = locate(tid)
        if loc:
            places[tid] = loc
        if i % 500 == 0:
            print("  finding tiles", i, "/", len(wanted), flush=True)

    unique = sorted(set(places.values()))
    print(len(places), "tiles found,", len(unique), "distinct; downloading", round(sum(l for _, l in unique) / 1048576, 1), "MB")
    with ThreadPoolExecutor(8) as pool:
        blobs = dict(zip(unique, pool.map(lambda p: fetch(*p), unique)))

    # The style needs the layer list, which is in the world file's metadata.
    meta = fetch(header["metadata_offset"], header["metadata_length"])
    if header["internal_compression"] == Compression.GZIP:
        meta = gzip.decompress(meta)
    metadata = json.loads(meta)
    metadata["name"] = "PRIDE Bengaluru basemap"
    metadata["description"] = f"Bengaluru, cut from Protomaps build {build}. © OpenStreetMap contributors."

    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".part")
    with write(str(tmp)) as writer:
        for tid in sorted(places):
            writer.write_tile(tid, blobs[places[tid]])
        writer.finalize({
            "tile_type": header["tile_type"], "tile_compression": header["tile_compression"],
            "min_zoom": header["min_zoom"], "max_zoom": header["max_zoom"],
            "min_lon_e7": int(w * 1e7), "min_lat_e7": int(s * 1e7), "max_lon_e7": int(e * 1e7), "max_lat_e7": int(n * 1e7),
            "center_zoom": 11, "center_lon_e7": int((w + e) / 2 * 1e7), "center_lat_e7": int((s + n) / 2 * 1e7),
        }, metadata)
    tmp.replace(OUT)
    (OUT.parent / "bengaluru.json").write_text(json.dumps({"build": build, "bbox": BBOX, "tiles": len(places),
                                                           "bytes": OUT.stat().st_size, "made": time.strftime("%Y-%m-%dT%H:%M:%S")}, indent=1))
    print("Wrote", OUT, round(OUT.stat().st_size / 1048576, 1), "MB")


if __name__ == "__main__":
    main()
