"""The waste collector's side of the mobile app.

A collector signs in with their own account and sees only the pickups their agency gave them:

    assigned  ->  acknowledged  ->  on_the_way  ->  arrived  ->  (OTP)  ->  collected
    "I'll collect this"  "Start journey"   "I've arrived"   the household's code   what was collected

The household's full address and phone number are shown only after the collector acknowledges,
and only until the pickup is done. Location is taken only during a trip.
"""
import secrets
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import services as S
from .auth import collector_user
from .db import get_db
from .main import PHOTO_MAX_BYTES, PHOTO_TYPES, UPLOADS, WeighIn, abort404, checked_weights, iso, photo_out, trip_out
from .models import Assignment, Collector, Rating, Request, User

router = APIRouter(prefix="/api/collector", tags=["Collector app"])
DECLINE_REASONS = ["I'm not well today", "My vehicle isn't working", "Too far for me at that time", "I already have too many pickups", "Other"]
DONE = ("collected", "rated")


def pickup_out(db: Session, r: Request, detail: bool = False) -> dict:
    hh = r.household
    live = r.status == "assigned" and r.stage != "assigned"  # acknowledged and not yet done
    name = hh.name or "Household"
    note = db.scalar(select(Assignment.comment).where(Assignment.request_id == r.id).order_by(Assignment.id.desc())) or ""
    d = {
        "id": r.id, "code": r.code, "status": r.status, "step": S.step(r), "step_label": S.STEP_LABEL.get(S.step(r), r.status),
        "household": {"name": name if live else name.split()[0], "phone": hh.phone if live else None, "language": hh.language,
                      "lat": hh.lat if live else None, "lng": hh.lng if live else None,
                      "location_address": hh.location_address or "" if live else "",
                      "location_verified_at": iso(hh.location_verified_at) if live else None},
        "zone": {"id": r.zone.id, "no": r.zone.no, "name": r.zone.name},
        "address": r.address if live else None, "lat": r.lat if live else None, "lng": r.lng if live else None,
        "materials": [i.material.name for i in r.items],
        "requested": [{"material_id": i.material_id, "material": i.material.name} for i in r.items],
        "est_kg": r.est_kg, "scheduled_at": iso(r.scheduled_at), "note": note, "household_note": r.note if live else "",
        "partner": {"id": r.partner.id, "name": r.partner.name, "phone": r.partner.phone} if r.partner else None,
        "assigned_at": iso(r.assigned_at), "acknowledged_at": iso(r.acknowledged_at), "started_at": iso(r.started_at),
        "arrived_at": iso(r.arrived_at), "collected_at": iso(r.collected_at),
        "otp_tries": r.otp_tries or 0, "otp_locked": bool(r.otp_locked), "otp_ok": r.otp_ok_at is not None,
        "otp_tries_left": max(0, S.setting(db, "otp_tries") - (r.otp_tries or 0)),
        "total_kg": r.total_kg, "pickup_photo": r.pickup_photo,
        "has_photo": r.has_photo or bool(r.photos),
        "household_photos": [photo_out(p) for p in r.photos],
        "collector_photo": f"/api/collectors/{r.collector.id}/photo" if r.collector and r.collector.photo else "",
        "weighed": [{"material": w.material.name, "material_id": w.material_id, "kg": w.kg} for w in r.weighed],
        "rating": {"punctuality": r.rating.punctuality, "behaviour": r.rating.behaviour} if r.rating else None,
    }
    if detail:
        t = S.open_trip(db, r)
        d["trip"] = trip_out(db, t, trail=False) if t else None
    return d


def mine(db: Session, rid: int, user: User, *stages: str) -> Request:
    """One of this collector's own pickups, optionally only when it is at one of the given stages."""
    r = db.get(Request, rid)
    if not r or r.collector_id != user.collector_id:
        raise HTTPException(404, "This pickup is not on your list. Your agency may have given it to someone else.")
    if stages and (r.status != "assigned" or r.stage not in stages):
        raise HTTPException(400, f"This pickup is now \"{S.STEP_LABEL.get(S.step(r), r.status)}\". Pull down to refresh.")
    return r


@router.get("/summary", summary="My counts, ratings and the app's settings")
def summary(user: User = Depends(collector_user), db: Session = Depends(get_db)):
    cid = user.collector_id
    c = db.get(Collector, cid)
    base = select(func.count()).select_from(Request).where(Request.collector_id == cid)
    done = list(db.scalars(select(Request).where(Request.collector_id == cid, Request.status.in_(DONE))))
    ratings = list(db.scalars(select(Rating).where(Rating.collector_id == cid)))
    p = [x.punctuality for x in ratings if x.punctuality]
    b = [x.behaviour for x in ratings if x.behaviour]
    today = S.now().date()
    return {
        "collector": {"id": c.id, "code": c.code, "name": c.name, "phone": c.phone, "lat": c.lat, "lng": c.lng,
                      "partner": {"id": c.partner.id, "name": c.partner.name, "phone": c.partner.phone}},
        "new": db.scalar(base.where(Request.status == "assigned", Request.stage == "assigned")) or 0,
        "upcoming": db.scalar(base.where(Request.status == "assigned", Request.stage != "assigned")) or 0,
        "collected": len(done), "kg": round(sum(r.total_kg or 0 for r in done), 1),
        "today": sum(1 for r in done if r.collected_at and r.collected_at.date() == today),
        "punctuality": round(sum(p) / len(p), 1) if p else None, "behaviour": round(sum(b) / len(b), 1) if b else None,
        "ratings": len(b), "decline_reasons": DECLINE_REASONS,
        "track_seconds": S.setting(db, "track_seconds"), "otp_digits": S.setting(db, "otp_digits"),
    }


@router.get("/pickups", summary="My pickups: new (to acknowledge), open (all not yet collected) or done")
def pickups(scope: str = "open", user: User = Depends(collector_user), db: Session = Depends(get_db)):
    sel = select(Request).where(Request.collector_id == user.collector_id)
    if scope == "new":
        sel = sel.where(Request.status == "assigned", Request.stage == "assigned")
    elif scope == "done":
        sel = sel.where(Request.status.in_(DONE)).order_by(Request.collected_at.desc()).limit(100)
    else:
        sel = sel.where(Request.status == "assigned")
    rows = [pickup_out(db, r) for r in db.scalars(sel)]
    if scope != "done":  # the furthest along first, then by visit time
        order = {s: i for i, s in enumerate(reversed(S.STAGES))}
        rows.sort(key=lambda r: (order.get(r["step"], 9), r["scheduled_at"] or ""))
    return rows


@router.get("/pickups/{rid}", summary="One of my pickups")
def pickup(rid: int, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    return pickup_out(db, mine(db, rid, user), detail=True)


@router.get("/pickups/{rid}/photos", summary="Household waste photos for one of my pickups")
def pickup_photos(rid: int, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user)
    return [photo_out(p) for p in r.photos]


@router.post("/pickups/{rid}/acknowledge", summary="\"I'll collect this\": the household gets my name and an OTP on WhatsApp")
def acknowledge(rid: int, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user, "assigned")
    S.acknowledge(db, r, user)
    db.commit()
    return pickup_out(db, r, detail=True)


class ReasonIn(BaseModel):
    reason: str


@router.post("/pickups/{rid}/decline", summary="\"I can't go\": the pickup returns to my agency")
def decline(rid: int, body: ReasonIn, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user, "assigned", "acknowledged")
    S.decline(db, r, user, body.reason.strip()[:120] or "No reason given")
    db.commit()
    return {"ok": True}


class StartIn(BaseModel):
    lat: float | None = None
    lng: float | None = None
    mode: str = "scooter"  # scooter | foot
    planned_m: int | None = None  # road distance and time of the route shown in the app
    planned_s: int | None = None


@router.post("/pickups/{rid}/start", summary="Start the journey: the household is told, and my location is shared until I finish")
def start(rid: int, body: StartIn, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user, "acknowledged", "on_the_way")
    if r.stage == "acknowledged":
        S.start_journey(db, r, user, body.lat, body.lng, body.mode, body.planned_m, body.planned_s)
        db.commit()
    return pickup_out(db, r, detail=True)


class PointIn(BaseModel):
    lat: float
    lng: float
    accuracy: float | None = None
    at: str | None = None  # when the phone took it, if sent later


class LocationIn(BaseModel):
    points: list[PointIn] = []
    lat: float | None = None
    lng: float | None = None
    accuracy: float | None = None


@router.post("/pickups/{rid}/location", summary="My location during the trip (one point, or several saved while offline)")
def location(rid: int, body: LocationIn, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user)
    trip = S.open_trip(db, r) if r.status == "assigned" else None
    if not trip:
        return {"ok": True, "tracking": False}  # the trip is over: the app stops sending
    pts = list(body.points[:200])
    if body.lat is not None and body.lng is not None:
        pts.append(PointIn(lat=body.lat, lng=body.lng, accuracy=body.accuracy))
    rows = []
    for p in pts:
        try:
            at = datetime.fromisoformat(p.at.replace("Z", "")) if p.at else None
        except ValueError:
            at = None
        rows.append((p.lat, p.lng, p.accuracy, at))
    S.add_points(db, trip, rows)
    db.commit()
    return {"ok": True, "tracking": r.stage == "on_the_way", "travelled_m": trip.travelled_m or 0}


class WhereIn(BaseModel):
    lat: float | None = None
    lng: float | None = None


@router.post("/pickups/{rid}/arrived", summary="\"I've arrived\" at the household")
def arrived(rid: int, body: WhereIn, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user, "on_the_way", "acknowledged")
    S.arrived(db, r, user, body.lat, body.lng)
    db.commit()
    return pickup_out(db, r, detail=True)


class OtpIn(BaseModel):
    code: str


@router.post("/pickups/{rid}/otp", summary="Check the OTP the household gave; the collection form opens only when it is right")
def otp(rid: int, body: OtpIn, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user, "arrived")
    res = S.check_otp(db, r, body.code, user)
    db.commit()
    return {**res, "pickup": pickup_out(db, r, detail=True)}


class CollectIn(BaseModel):
    items: list[WeighIn]
    lat: float | None = None
    lng: float | None = None


@router.post("/pickups/{rid}/collected", summary="Record what was collected, by waste type in kg (after the OTP)")
def collected(rid: int, body: CollectIn, user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user, "arrived")
    if not r.otp_ok_at:
        raise HTTPException(400, "Enter the household's OTP first.")
    S.mark_collected(db, r, checked_weights(db, body.items), "", user, body.lat, body.lng)
    db.commit()
    db.refresh(r)
    return pickup_out(db, r, detail=True)


@router.post("/pickups/{rid}/photo", summary="Add an optional photo of the collected waste")
def photo(rid: int, file: UploadFile = File(...), user: User = Depends(collector_user), db: Session = Depends(get_db)):
    r = mine(db, rid, user)
    if r.status not in DONE and not r.otp_ok_at:
        raise HTTPException(400, "A photo can be added once the OTP is checked.")
    ext = Path(file.filename or "photo.jpg").suffix.lower() or ".jpg"
    if ext not in PHOTO_TYPES:
        raise HTTPException(400, "Send a photo (JPG, PNG, WEBP or HEIC).")
    data = file.file.read(PHOTO_MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "The photo is empty.")
    if len(data) > PHOTO_MAX_BYTES:
        raise HTTPException(400, "The photo is larger than 10 MB.")
    name = f"{r.code}-{secrets.token_hex(4)}{ext}"
    (UPLOADS / name).write_bytes(data)
    r.pickup_photo = f"/uploads/{name}"
    S.log(db, r, user.name, "Added a photo of the collected waste", kind="Collection")
    db.commit()
    return {"pickup_photo": r.pickup_photo}
