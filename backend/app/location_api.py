"""Public, token-gated household GPS location picker APIs with zone polygon validation."""

from datetime import timedelta
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from . import i18n as I
from . import services as S
from .db import get_db
from .models import Household, LocationToken, Zone, ZoneBoundaryVersion

router = APIRouter(prefix="/api/location", tags=["location"])

ZONES_GEOJSON_PATH = Path(__file__).resolve().parent / "data" / "pride_zones.geojson"
ZONES_DISPLAY_GEOJSON_PATH = Path(__file__).resolve().parent / "data" / "pride_zones_display.geojson"


class LocationSubmit(BaseModel):
    lat: float
    lng: float
    location_address: str = ""
    accuracy: float | None = None


def _float_env(name: str, default: float) -> float:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _int_env(name: str, default: int, minimum: int = 1) -> int:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    raw = (os.getenv(name) or "").strip().lower()
    if not raw:
        return default
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return default


def polygon_mode() -> str:
    """Return configured polygon validation mode: enforce | warn | off."""
    raw = (os.getenv("LOCATION_POLYGON_MODE") or "enforce").strip().lower()
    return raw if raw in ("enforce", "warn", "off") else "enforce"


def location_config() -> dict:
    """Return configurable Bengaluru centre, bounds, polygon mode, and token TTL settings."""
    return {
        "token_minutes": _int_env("LOCATION_TOKEN_MINUTES", 30, minimum=1),
        "default_lat": _float_env("LOCATION_DEFAULT_LAT", 12.9716),
        "default_lng": _float_env("LOCATION_DEFAULT_LNG", 77.5946),
        "bounds_enabled": _bool_env("LOCATION_BOUNDS_ENABLED", True),
        "lat_min": _float_env("LOCATION_LAT_MIN", 12.70),
        "lat_max": _float_env("LOCATION_LAT_MAX", 13.25),
        "lng_min": _float_env("LOCATION_LNG_MIN", 77.28),
        "lng_max": _float_env("LOCATION_LNG_MAX", 77.92),
        "polygon_mode": polygon_mode(),
    }


@lru_cache(maxsize=1)
def load_zone_boundaries() -> dict:
    """Load the canonical WGS84/EPSG:4326 PRIDE zone GeoJSON FeatureCollection."""
    if not ZONES_GEOJSON_PATH.exists():
        return {"type": "FeatureCollection", "crs": "EPSG:4326", "status": "PROVISIONAL", "features": []}
    with ZONES_GEOJSON_PATH.open(encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_zone_display_boundaries() -> dict:
    """Load dissolved exterior-only GeoJSON FeatureCollection for map display."""
    if not ZONES_DISPLAY_GEOJSON_PATH.exists():
        return load_zone_boundaries()
    with ZONES_DISPLAY_GEOJSON_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def get_zone_feature(zone_id: int | None = None, zone_code: str = "") -> dict | None:
    """Find the GeoJSON Feature for a PRIDE zone by zone_id or code."""
    fc = load_zone_boundaries()
    code_low = (zone_code or "").strip().lower()
    for feat in fc.get("features") or []:
        props = feat.get("properties") or {}
        if zone_id is not None and props.get("zone_id") == zone_id:
            return feat
        if code_low and str(props.get("code") or "").strip().lower() == code_low:
            return feat
    return None


def get_zone_display_feature(zone_id: int | None = None, zone_code: str = "") -> dict | None:
    """Find the dissolved exterior display GeoJSON Feature for a PRIDE zone."""
    fc = load_zone_display_boundaries()
    code_low = (zone_code or "").strip().lower()
    for feat in fc.get("features") or []:
        props = feat.get("properties") or {}
        if zone_id is not None and props.get("zone_id") == zone_id:
            return feat
        if code_low and str(props.get("code") or "").strip().lower() == code_low:
            return feat
    return get_zone_feature(zone_id, zone_code)


def _point_on_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float, eps: float = 1e-11) -> bool:
    if min(x1, x2) - eps <= px <= max(x1, x2) + eps and min(y1, y2) - eps <= py <= max(y1, y2) + eps:
        dx, dy = x2 - x1, y2 - y1
        if abs(dx) <= eps and abs(dy) <= eps:
            return abs(px - x1) <= eps and abs(py - y1) <= eps
        cross = abs((px - x1) * dy - (py - y1) * dx)
        seg_len = math.hypot(dx, dy)
        return (cross / seg_len) <= eps
    return False


def _point_in_ring(lng: float, lat: float, ring: list, *, on_edge_inside: bool = True) -> bool:
    if not ring or len(ring) < 3:
        return False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        if _point_on_segment(lng, lat, x1, y1, x2, y2):
            return on_edge_inside

    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def _point_in_polygon_coords(lng: float, lat: float, poly_coords: list) -> bool:
    if not poly_coords or not _point_in_ring(lng, lat, poly_coords[0], on_edge_inside=True):
        return False
    for hole in poly_coords[1:]:
        if _point_in_ring(lng, lat, hole, on_edge_inside=False):
            return False
    return True


def point_in_geometry(lng: float, lat: float, geometry: dict | None) -> bool:
    """Check if (lng, lat) lies inside or on the boundary of a GeoJSON Polygon/MultiPolygon."""
    if not geometry:
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        return _point_in_polygon_coords(lng, lat, coords)
    if gtype == "MultiPolygon":
        return any(_point_in_polygon_coords(lng, lat, poly) for poly in coords)
    return False


def _iso(dt) -> str | None:
    return dt.isoformat(timespec="seconds") if dt else None


def hash_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of a raw location-picker token."""
    return hashlib.sha256((raw_token or "").strip().encode("utf-8")).hexdigest()


def create_location_token(
    db: Session,
    household_id: int,
    purpose: str = "pickup",
    ttl_minutes: int | None = None,
    zone_id: int | None = None,
) -> tuple[str, LocationToken]:
    """Generate a single-use random token and persist only its SHA-256 hash."""
    cfg = location_config()
    ttl = max(1, int(ttl_minutes)) if ttl_minutes is not None else cfg["token_minutes"]
    now = S.now()
    raw_token = secrets.token_urlsafe(32)
    zone_obj = db.get(Zone, zone_id) if zone_id is not None else None
    boundary_version_id = zone_obj.published_version_id if zone_obj else None
    row = LocationToken(
        token_hash=hash_token(raw_token),
        household_id=household_id,
        zone_id=zone_id,
        boundary_version_id=boundary_version_id,
        purpose=(purpose or "pickup")[:32],
        expires_at=now + timedelta(minutes=ttl),
        created_at=now,
    )
    db.add(row)
    db.flush()
    return raw_token, row


def _resolve_zone_features(
    db: Session,
    zone_obj: Zone | None,
    boundary_version_id: int | None = None,
) -> tuple[dict | None, dict | None]:
    """Resolve validation and display GeoJSON features from DB version (or static GeoJSON fallback)."""
    bv = db.get(ZoneBoundaryVersion, boundary_version_id) if boundary_version_id else None
    if bv is None and zone_obj and zone_obj.published_version_id:
        bv = db.get(ZoneBoundaryVersion, zone_obj.published_version_id)
    if bv is not None:
        try:
            vf = json.loads(bv.validation_geojson)
            df = json.loads(bv.display_geojson) if bv.display_geojson else vf
            return vf, df
        except ValueError:
            pass
    if zone_obj:
        return (
            get_zone_feature(zone_obj.id, zone_obj.code),
            get_zone_display_feature(zone_obj.id, zone_obj.code),
        )
    return None, None


def build_location_url(raw_token: str) -> str:
    """Build the public location-picker URL without exposing household IDs or phones."""
    base = (os.getenv("PUBLIC_WEB_URL") or "").strip().rstrip("/")
    path = f"/location/{raw_token}"
    return f"{base}{path}" if base else path


def whatsapp_return_url() -> str:
    """Return a business WhatsApp deep link (never containing any customer phone number)."""
    digits = "".join(ch for ch in (os.getenv("WA_WABA_NUMBER") or "") if ch.isdigit())
    return f"https://wa.me/{digits}" if digits else "https://wa.me/"


def validate_coordinates(
    lat: float,
    lng: float,
    accuracy: float | None = None,
) -> tuple[float, float, float | None]:
    """Validate coordinate finiteness, global bounds, and configured service area."""
    if not (isinstance(lat, (int, float)) and isinstance(lng, (int, float))):
        raise HTTPException(422, "Invalid coordinates.")
    lat_f = float(lat)
    lng_f = float(lng)
    if not (math.isfinite(lat_f) and math.isfinite(lng_f)):
        raise HTTPException(422, "Coordinates must be finite numbers.")
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lng_f <= 180.0):
        raise HTTPException(422, "Coordinates are out of global latitude/longitude range.")
    if lat_f == 0.0 and lng_f == 0.0:
        raise HTTPException(422, "Please select a valid house location on the map.")

    acc_f: float | None = None
    if accuracy is not None:
        acc_f = float(accuracy)
        if not math.isfinite(acc_f) or acc_f < 0.0 or acc_f > 50000.0:
            raise HTTPException(422, "Invalid GPS accuracy value.")

    cfg = location_config()
    if cfg["bounds_enabled"]:
        if not (cfg["lat_min"] <= lat_f <= cfg["lat_max"] and cfg["lng_min"] <= lng_f <= cfg["lng_max"]):
            raise HTTPException(
                422,
                "Selected location is outside the configured Bengaluru service area.",
            )

    return round(lat_f, 7), round(lng_f, 7), round(acc_f, 2) if acc_f is not None else None


def _eligible_published_validation_features(db: Session) -> list[dict]:
    """Return validation GeoJSON features for all active zones with a published boundary."""
    features: list[dict] = []
    has_version_rows = False
    if hasattr(db, "scalars"):
        has_version_rows = db.scalar(select(ZoneBoundaryVersion.id).limit(1)) is not None
        for z in db.scalars(select(Zone).where(Zone.is_active == True).order_by(Zone.no)):  # noqa: E712
            if not z.published_version_id:
                continue
            bv = db.get(ZoneBoundaryVersion, z.published_version_id)
            if not bv or bv.status != "published":
                continue
            try:
                feat = json.loads(bv.validation_geojson)
            except ValueError:
                continue
            if isinstance(feat, dict):
                features.append(feat)
    if features or has_version_rows:
        return features
    return list(load_zone_boundaries().get("features") or [])


@router.get("/boundaries")
def get_zone_boundaries(db: Session = Depends(get_db)):
    """Return active published WGS84 display GeoJSON FeatureCollection (DB first, static fallback)."""
    features = []
    has_version_rows = False
    if hasattr(db, "scalars"):
        has_version_rows = db.scalar(select(ZoneBoundaryVersion.id).limit(1)) is not None
        for z in db.scalars(select(Zone).where(Zone.is_active == True).order_by(Zone.no)):  # noqa: E712
            if not z.published_version_id:
                continue
            bv = db.get(ZoneBoundaryVersion, z.published_version_id)
            if not bv or bv.status != "published":
                continue
            raw_geo = bv.display_geojson or bv.validation_geojson
            try:
                feat = json.loads(raw_geo)
            except ValueError:
                continue
            if isinstance(feat, dict):
                props = dict(feat.get("properties") or {})
                props.setdefault("zone_id", z.id)
                props.setdefault("zone_no", z.no)
                props.setdefault("code", z.code)
                props.setdefault("name", z.name)
                props["published_version_id"] = bv.id
                props["version_no"] = bv.version_no
                feat["properties"] = props
                features.append(feat)
    if features or has_version_rows:
        return {"type": "FeatureCollection", "crs": "EPSG:4326", "features": features}
    return load_zone_display_boundaries()


@router.get("/{token}")
def get_location_token(token: str, db: Session = Depends(get_db)):
    """Validate a public location-picker token and return map + zone boundary configuration."""
    clean_token = (token or "").strip()
    if not clean_token or len(clean_token) > 256:
        raise HTTPException(404, "Location link is invalid.")

    row = db.get(LocationToken, hash_token(clean_token))
    if not row:
        raise HTTPException(404, "Location link is invalid.")

    now = S.now()
    if row.used_at is not None:
        raise HTTPException(410, "This location link has already been used.")
    if row.expires_at <= now:
        raise HTTPException(410, "This location link has expired.")

    hh = db.get(Household, row.household_id)
    if not hh:
        raise HTTPException(404, "Household record not found.")

    cfg = location_config()
    zone_obj = db.get(Zone, row.zone_id) if row.zone_id else None
    zone_feature, zone_display_feature = _resolve_zone_features(db, zone_obj, row.boundary_version_id) if row.zone_id else (None, None)
    center = (
        {"lat": zone_obj.lat, "lng": zone_obj.lng}
        if zone_obj and zone_obj.lat is not None and zone_obj.lng is not None
        else {"lat": cfg["default_lat"], "lng": cfg["default_lng"]}
    )

    return {
        "valid": True,
        "purpose": row.purpose,
        "expires_at": _iso(row.expires_at),
        "default_center": center,
        "polygon_mode": cfg["polygon_mode"],
        "zone": {
            "id": zone_obj.id,
            "no": zone_obj.no,
            "code": zone_obj.code,
            "name": zone_obj.name,
            "feature": zone_feature,
            "display_feature": zone_display_feature,
        } if zone_obj else None,
        "bounds": {
            "enabled": cfg["bounds_enabled"],
            "lat_min": cfg["lat_min"],
            "lat_max": cfg["lat_max"],
            "lng_min": cfg["lng_min"],
            "lng_max": cfg["lng_max"],
        },
        "existing_location": {
            "lat": hh.lat,
            "lng": hh.lng,
            "location_address": hh.location_address or "",
            "location_verified_at": _iso(hh.location_verified_at),
        },
    }


@router.post("/{token}")
def submit_location(token: str, body: LocationSubmit, db: Session = Depends(get_db)):
    """Atomically consume a single-use token, enforce zone polygon bounds, and save GPS coordinates."""
    clean_token = (token or "").strip()
    if not clean_token or len(clean_token) > 256:
        raise HTTPException(404, "Location link is invalid.")

    lat_f, lng_f, acc_f = validate_coordinates(body.lat, body.lng, body.accuracy)
    clean_address = (body.location_address or "").strip()[:255]
    token_hash = hash_token(clean_token)
    now = S.now()

    row = db.get(LocationToken, token_hash)
    if not row:
        raise HTTPException(404, "Location link is invalid.")
    if row.used_at is not None:
        raise HTTPException(409, "This location link has already been used.")
    if row.expires_at <= now:
        raise HTTPException(410, "This location link has expired.")

    mode = polygon_mode()
    polygon_warning = ""
    if row.zone_id and mode in ("enforce", "warn"):
        zone_obj = db.get(Zone, row.zone_id)
        zone_feature, _ = _resolve_zone_features(db, zone_obj, row.boundary_version_id)
        zone_name = zone_obj.name if zone_obj else f"Zone {row.zone_id}"
        if zone_feature and not point_in_geometry(lng_f, lat_f, zone_feature.get("geometry")):
            if mode == "enforce":
                raise HTTPException(
                    422,
                    f"Selected location is outside the {zone_name} service area boundary.",
                )
            polygon_warning = f"Selected location is outside the provisional {zone_name} boundary."
    elif mode in ("enforce", "warn"):
        eligible = _eligible_published_validation_features(db)
        if not eligible:
            if mode == "enforce":
                raise HTTPException(422, "No active service area boundaries are available to validate this location.")
            polygon_warning = "No active service area boundaries are available to validate this location."
        elif not any(point_in_geometry(lng_f, lat_f, feat.get("geometry")) for feat in eligible):
            if mode == "enforce":
                raise HTTPException(422, "Selected location is outside all active PRIDE service area boundaries.")
            polygon_warning = "Selected location is outside all active PRIDE service area boundaries."

    try:
        res = db.execute(
            update(LocationToken)
            .where(
                LocationToken.token_hash == token_hash,
                LocationToken.used_at.is_(None),
                LocationToken.expires_at > now,
            )
            .values(used_at=now)
        )
        if res.rowcount != 1:
            db.rollback()
            raise HTTPException(409, "This location link has already been used or expired.")

        hh = db.get(Household, row.household_id)
        if not hh:
            db.rollback()
            raise HTTPException(404, "Household record not found.")

        hh.lat = lat_f
        hh.lng = lng_f
        hh.location_address = clean_address
        hh.location_accuracy = acc_f
        hh.location_verified_at = now
        if row.purpose == "pickup":
            chat_data = json.loads(hh.chat_data or "{}")
            if hh.chat_state == "p_location" or (
                hh.chat_state == "menu" and chat_data.get("pending_stage") == "p_location"
            ):
                chat_data.pop("pending_stage", None)
                chat_data["location_updated"] = True
                if row.zone_id:
                    chat_data["zone_id"] = row.zone_id
                hh.chat_state = "p_address_text"
                hh.chat_data = json.dumps(chat_data)
                S.bot_say(db, hh, I.t(hh.language, "location_confirmed") + "\n\n" + I.t(hh.language, "addr_ask"))
        db.commit()
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise HTTPException(500, "Could not save location. Please try again.")

    return {
        "ok": True,
        "lat": hh.lat,
        "lng": hh.lng,
        "location_address": hh.location_address,
        "location_accuracy": hh.location_accuracy,
        "location_verified_at": _iso(hh.location_verified_at),
        "zone_id": row.zone_id,
        "polygon_warning": polygon_warning,
        "whatsapp_url": whatsapp_return_url(),
    }
