"""PRIDE routing service: shortest road routes for Bengaluru, from OpenStreetMap data.

It runs the open-source Valhalla engine inside this process, on a road graph built by
build.sh from the Karnataka extract. Nothing outside this machine is called, and
nothing is paid for.

    .venv/bin/uvicorn service:app --host 127.0.0.1 --port 8002

The PRIDE API passes /api/routing/* through to this service, so the web MIS and the
mobile app use one server address.
"""
import json
import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
BASEMAP = DATA / "basemap"

app = FastAPI(title="PRIDE routing", description="Road routes for Bengaluru from OpenStreetMap data (Valhalla).")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], expose_headers=["Content-Range", "Accept-Ranges", "Content-Length"])

# Karnataka, with a small margin: the area the road graph covers.
LAT = (11.5, 18.6)
LNG = (74.0, 78.7)
MODES = {"scooter": "motor_scooter", "foot": "pedestrian", "car": "auto", "bicycle": "bicycle"}
LANGS = {"en": "en-US", "hi": "hi-IN"}
# The engine has no live traffic and would assume open roads. Bengaluru's streets are slow,
# so motor vehicles are capped at a city speed (km/h). Change it with ROUTING_CITY_SPEED.
CITY_SPEED = max(20, min(60, int(os.environ.get("ROUTING_CITY_SPEED", "25"))))


def costing(mode: str) -> dict:
    name = MODES[mode]
    out = {"costing": name}
    if mode in ("scooter", "car"):
        out["costing_options"] = {name: {"top_speed": CITY_SPEED}}
    return out
# Valhalla maneuver type -> a simple turn word the apps can pick an arrow for.
TURNS = {1: "depart", 2: "depart", 3: "depart", 4: "arrive", 5: "arrive", 6: "arrive", 7: "straight", 8: "straight",
         9: "slight-right", 10: "right", 11: "sharp-right", 12: "uturn", 13: "uturn", 14: "sharp-left", 15: "left",
         16: "slight-left", 17: "straight", 18: "right", 19: "left", 20: "right", 21: "left", 22: "straight",
         23: "slight-right", 24: "slight-left", 25: "straight", 26: "roundabout", 27: "roundabout"}

_actor = None
_load_lock = threading.Lock()
_call_lock = threading.Lock()   # one request at a time through the engine; volumes are small
_hits: dict[str, deque] = defaultdict(deque)
RATE = 240                       # requests per minute from one address


def engine():
    """Loads the road graph on first use."""
    global _actor
    if _actor is None:
        with _load_lock:
            if _actor is None:
                cfg = DATA / "valhalla.json"
                if not cfg.exists():
                    raise HTTPException(503, "The road graph is not built yet. Run build.sh in prototype/routing.")
                import valhalla
                _actor = valhalla.Actor(str(cfg))
    return _actor


def call(method: str, body: dict) -> dict:
    try:
        with _call_lock:
            out = getattr(engine(), method)(body)
        return json.loads(out) if isinstance(out, str) else out
    except HTTPException:
        raise
    except Exception as e:  # the engine reports problems as text or JSON text
        text = str(e)
        if "No suitable edges" in text or "171" in text:
            raise HTTPException(422, "No road was found near one of the points.")
        if "No path could be found" in text or "442" in text:
            raise HTTPException(422, "No road route connects these two points.")
        if "exceeds the max" in text or "154" in text:
            raise HTTPException(422, "These points are too far apart for this way of travelling.")
        raise HTTPException(500, f"Routing failed: {text[:200]}")


@app.middleware("http")
async def limit(request: Request, call_next):
    """A small per-address limit, so an open route endpoint can't be hammered."""
    if request.url.path in ("/route", "/matrix", "/match"):
        ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
        now, q = time.time(), _hits[ip]
        while q and q[0] < now - 60:
            q.popleft()
        if len(q) >= RATE:
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "Too many routing requests. Wait a minute."}, status_code=429)
        q.append(now)
    return await call_next(request)


class Point(BaseModel):
    lat: float = Field(ge=LAT[0], le=LAT[1])
    lng: float = Field(ge=LNG[0], le=LNG[1])

    def loc(self):
        return {"lat": self.lat, "lon": self.lng}


Mode = Literal["scooter", "foot", "car", "bicycle"]


class RouteIn(BaseModel):
    start: Point
    end: Point
    mode: Mode = "scooter"
    lang: Literal["en", "hi"] = "en"


class MatrixIn(BaseModel):
    sources: list[Point] = Field(min_length=1, max_length=25)
    targets: list[Point] = Field(min_length=1, max_length=25)
    mode: Mode = "scooter"


class TrailPoint(Point):
    t: float | None = None       # seconds since the epoch, if known


class MatchIn(BaseModel):
    points: list[TrailPoint] = Field(min_length=2, max_length=2000)
    mode: Mode = "scooter"


def decode(shape: str) -> list[list[float]]:
    """Valhalla's encoded polyline (6 decimal places) -> [[lat, lng], ...]."""
    out, i, lat, lng = [], 0, 0, 0
    while i < len(shape):
        for which in (0, 1):
            shift = result = 0
            while True:
                b = ord(shape[i]) - 63
                i += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            d = ~(result >> 1) if result & 1 else result >> 1
            if which == 0:
                lat += d
            else:
                lng += d
        out.append([lat / 1e6, lng / 1e6])
    return out


def built_at() -> str | None:
    f = DATA / "built_at.txt"
    return f.read_text().strip() if f.exists() else None


@app.get("/health")
def health():
    ready = (DATA / "valhalla.json").exists()
    version = None
    if ready:
        try:
            import valhalla
            version = getattr(valhalla, "__version__", None)
        except Exception:
            ready = False
    maps = sorted(p.name for p in BASEMAP.glob("*.pmtiles")) if BASEMAP.exists() else []
    return {"ok": ready, "engine": f"Valhalla {version}" if version else "Valhalla", "data": "OpenStreetMap, Karnataka extract",
            "built_at": built_at(), "city_speed_kmh": CITY_SPEED, "modes": list(MODES), "languages": list(LANGS), "basemaps": maps,
            "attribution": "© OpenStreetMap contributors"}


@app.post("/route")
def route(body: RouteIn):
    """The shortest road route between two points, with turn-by-turn steps."""
    res = call("route", {"locations": [body.start.loc(), body.end.loc()], **costing(body.mode),
                         "directions_options": {"units": "kilometers", "language": LANGS[body.lang]}})
    trip = res["trip"]
    leg = trip["legs"][0]
    coords = decode(leg["shape"])
    steps, at = [], 0.0
    for m in leg["maneuvers"]:
        metres = m["length"] * 1000
        steps.append({"text": m["instruction"], "at": round(at), "distanceM": round(metres), "seconds": round(m["time"]),
                      "turn": TURNS.get(m["type"], "straight"), "streets": m.get("street_names", []),
                      "index": m.get("begin_shape_index", 0)})
        at += metres
    return {"distanceM": round(trip["summary"]["length"] * 1000), "durationS": round(trip["summary"]["time"]),
            "coords": coords, "steps": steps, "mode": body.mode, "lang": body.lang,
            "source": "PRIDE routing server (Valhalla, OpenStreetMap)", "attribution": "© OpenStreetMap contributors"}


@app.post("/matrix")
def matrix(body: MatrixIn):
    """Road distance and time from every source to every target (for 'nearest by road')."""
    res = call("matrix", {"sources": [p.loc() for p in body.sources], "targets": [p.loc() for p in body.targets],
                          **costing(body.mode), "units": "kilometers"})
    rows = [[{"distanceM": None if c.get("distance") is None else round(c["distance"] * 1000),
              "durationS": None if c.get("time") is None else round(c["time"])} for c in row]
            for row in res["sources_to_targets"]]
    return {"rows": rows, "mode": body.mode}


@app.post("/match")
def match(body: MatchIn):
    """Snaps a GPS trail onto the roads it most likely followed."""
    shape = [{**p.loc(), **({"time": p.t} if p.t is not None else {})} for p in body.points]
    res = call("trace_route", {"shape": shape, **costing(body.mode), "shape_match": "map_snap",
                               "trace_options": {"gps_accuracy": 15, "search_radius": 35},
                               "directions_options": {"units": "kilometers"}})
    coords = []
    for leg in res["trip"]["legs"]:
        coords.extend(decode(leg["shape"]))
    return {"distanceM": round(res["trip"]["summary"]["length"] * 1000), "coords": coords}


@app.get("/basemap/{name}")
def basemap(name: str):
    """The Bengaluru map file (PMTiles) and its style. Supports byte ranges, so maps can read parts of it."""
    if "/" in name or ".." in name or not name.endswith((".pmtiles", ".json")):
        raise HTTPException(404, "Not found")
    path = BASEMAP / name
    if not path.is_file():
        raise HTTPException(404, "This map file has not been made yet. Run make_basemap.py.")
    media = "application/json" if name.endswith(".json") else "application/vnd.pmtiles"
    return FileResponse(path, media_type=media, headers={"Cache-Control": "public, max-age=86400"})
