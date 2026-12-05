# PRIDE routing: shortest road routes and the Bengaluru map

Open source and free to run. Nothing here calls a paid or outside service.

| Part | What it is |
|---|---|
| `service.py` | A small FastAPI service around the Valhalla routing engine. Port 8002. |
| `build.sh` | Downloads the Karnataka OpenStreetMap extract (129 MB) and builds the road graph (about 330 MB). |
| `make_basemap.py` | Cuts the Bengaluru map file (`data/basemap/bengaluru.pmtiles`, about 37 MB) from the free Protomaps world map. |
| `data/` | The downloaded and built data. Not kept in source bundles; rebuild it on each machine. |

The PRIDE API passes `/api/routing/*` through to this service (`backend/app/routing.py`),
so the web MIS and the mobile app use one server address.

## Set up (once per machine)

Needs Python 3.12 or newer (the engine's package requires it).

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash build.sh                       # road graph: a few minutes, about 3 GB of memory
.venv/bin/python make_basemap.py    # Bengaluru map file
```

## Run

```bash
.venv/bin/uvicorn service:app --host 127.0.0.1 --port 8002
```

- `POST /route` `{start:{lat,lng}, end:{lat,lng}, mode, lang}`: shortest road route with turn-by-turn steps.
  `mode` is `scooter` (default), `foot`, `car` or `bicycle`; `lang` is `en` or `hi`.
- `POST /matrix` `{sources:[…], targets:[…], mode}`: road distance and time between many points (up to 25 × 25).
- `POST /match` `{points:[{lat,lng,t?}…]}`: snaps a GPS trail onto the roads.
- `GET /health`: engine, data date, city speed.
- `GET /basemap/bengaluru.pmtiles`: the map file, with byte ranges.

## Things to know

- **No live traffic.** Motor vehicles are capped at a city speed, 25 km/h by default, so arrival
  times are realistic for Bengaluru. Change it with the `ROUTING_CITY_SPEED` environment variable.
- **Area:** Karnataka. Points outside it are refused.
- **Limit:** 240 requests a minute from one address.
- **Refreshing the map data:** run `bash build.sh --refresh` and `make_basemap.py` again, then restart the
  service. Monthly is plenty.
- **Credit:** show "© OpenStreetMap contributors" wherever the map or a route appears.
