"""Road routes and the Bengaluru map, for the web MIS and the mobile app.

The routing engine (open-source Valhalla, on OpenStreetMap data) runs as its own small
service in prototype/routing. This module passes /api/routing/* through to it, so the
apps talk to one server. Nothing is sent to any outside service.

    POST /api/routing/route    shortest road route between two points, with turn-by-turn steps
    POST /api/routing/matrix   road distance and time from several points to several others
    POST /api/routing/match    snaps a GPS trail onto the roads
    GET  /api/routing/health   whether the engine is ready
    GET  /api/routing/basemap/bengaluru.pmtiles   the Bengaluru map file (byte ranges supported)

ROUTING_URL (default http://127.0.0.1:8002) says where the service listens.
"""
import os
import urllib.error
import urllib.request

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

router = APIRouter(prefix="/api/routing")
BASE = os.environ.get("ROUTING_URL", "http://127.0.0.1:8002").rstrip("/")
PASS_DOWN = ("content-type", "range", "if-none-match", "if-modified-since")
PASS_UP = ("content-type", "content-length", "content-range", "accept-ranges", "cache-control", "etag", "last-modified")


def forward(path: str, request: Request, body: bytes | None):
    headers = {k: v for k, v in request.headers.items() if k.lower() in PASS_DOWN}
    # The routing service limits requests per address, so it needs the caller's, not ours.
    client = request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")
    if client:
        headers["X-Forwarded-For"] = client
    req = urllib.request.Request(f"{BASE}/{path}", data=body, headers=headers, method=request.method)
    try:
        up = urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as e:      # the service answered with an error: pass it on as it is
        return Response(e.read(), status_code=e.code, media_type=e.headers.get("content-type", "application/json"))
    except (urllib.error.URLError, OSError):
        raise HTTPException(503, "The routing service is not running. Start it from prototype/routing.")
    out = {k: v for k, v in up.headers.items() if k.lower() in PASS_UP}

    def chunks():
        with up:
            while True:
                block = up.read(65536)
                if not block:
                    return
                yield block

    return StreamingResponse(chunks(), status_code=up.status, headers=out)


@router.get("/{path:path}")
def routing_get(path: str, request: Request):
    return forward(path, request, None)


@router.post("/{path:path}")
async def routing_post(path: str, request: Request):
    body = await request.body()
    if len(body) > 512_000:
        raise HTTPException(413, "That request is too large.")
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(forward, path, request, body)
