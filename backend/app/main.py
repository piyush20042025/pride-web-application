"""PRIDE API (FastAPI). One server for the web MIS, the mobile app (agencies and waste collectors) and the WhatsApp simulator."""
import json
import os
import secrets
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import hashlib
import mimetypes

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import bot
from . import i18n as I
from . import media as M
from . import services as S
from .db import BASE_DIR, Base, engine, get_db
from .models import (
    Alert, Campaign, Document, DocumentEvent, DocumentVersion, Answer, Assignment, Collector, Event, Festival, HelpArticle, Household, LoginEvent, Material, Message,
    Notification, Partner, PickupItem, Query, Question, QuestionSet, Rating, Request, RequestPhoto, Routing, Send, SetQuestion, Trip,
    TripPoint, User, Zone,
)

from .upgrade import ensure_columns  # noqa: E402
from . import activity as A  # noqa: E402
from .auth import WEB_ROLES, admin, allowed, current_session, current_user, partner_user, router as auth_router, user_out  # noqa: E402,F401

ensure_columns()  # adds any missing tables and columns; existing data is kept
app = FastAPI(title="PRIDE API", version="0.3", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
app.add_middleware(A.ActivityMiddleware)  # notes who is calling and from where, for the activity log
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

app.include_router(auth_router)

UPLOADS = BASE_DIR / "uploads"
UPLOADS.mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS), name="uploads")

# ---------------------------------------------------------------- shared shapes

def iso(dt):
    return dt.isoformat() if dt else None


def photo_out(p: RequestPhoto) -> dict:
    return {
        "id": p.id,
        "request_id": p.request_id,
        "household_id": p.household_id,
        "mime": p.mime,
        "size": p.size,
        "created_at": iso(p.created_at),
        "url": f"/api/requests/{p.request_id}/photos/{p.id}" if p.request_id else "",
    }


def request_out(r: Request, full_phone: bool = False) -> dict:
    at = S.now()
    hh = r.household
    return {
        "id": r.id, "code": r.code, "status": r.status,
        # status keeps its six values; step adds where the collector is while a pickup is assigned
        "step": S.step(r), "step_label": S.STEP_LABEL.get(S.step(r), r.status),
        "assigned_at": iso(r.assigned_at), "acknowledged_at": iso(r.acknowledged_at), "started_at": iso(r.started_at),
        "arrived_at": iso(r.arrived_at), "otp_sent": bool(r.otp_hash), "otp_tries": r.otp_tries or 0,
        "otp_locked": bool(r.otp_locked), "otp_ok": r.otp_ok_at is not None, "recorded_by": r.recorded_by or "",
        "household": {"id": hh.id, "code": hh.code, "name": hh.name or "Household",
                      "phone": hh.phone if full_phone else S.mask_phone(hh.phone), "language": hh.language,
                      "lat": hh.lat, "lng": hh.lng, "location_address": hh.location_address or "",
                      "location_accuracy": hh.location_accuracy, "location_verified_at": iso(hh.location_verified_at)},
        "zone": {"id": r.zone.id, "no": r.zone.no, "name": r.zone.name},
        "address": r.address, "lat": r.lat, "lng": r.lng,
        "materials": [i.material.name for i in r.items], "est_kg": r.est_kg,
        "preferred_at": iso(r.preferred_at), "created_at": iso(r.created_at), "note": r.note,
        "has_photo": r.has_photo or bool(r.photos),
        "household_photos": [photo_out(p) for p in r.photos],
        "hours_open": round(((r.collected_at or at) - r.created_at).total_seconds() / 3600, 1),
        "late": S.late(r, at),
        "partner": {"id": r.partner.id, "name": r.partner.name} if r.partner else None,
        "collector": {"id": r.collector.id, "code": r.collector.code, "name": r.collector.name,
                      "phone": r.collector.phone, "lat": r.collector.lat, "lng": r.collector.lng,
                      "photo": f"/api/collectors/{r.collector.id}/photo" if r.collector.photo else ""} if r.collector else None,
        "scheduled_at": iso(r.scheduled_at), "collected_at": iso(r.collected_at), "total_kg": r.total_kg,
        "weighed": [{"material": w.material.name, "material_id": w.material_id, "kg": w.kg} for w in r.weighed],
        "pickup_photo": r.pickup_photo,
        "rating": {"punctuality": r.rating.punctuality, "behaviour": r.rating.behaviour} if r.rating else None,
        "requested": [{"material_id": i.material_id, "material": i.material.name} for i in r.items],
        "can_correct": S.can_correct(r, at),
        "correct_until": iso(r.collected_at + timedelta(days=S.EDIT_DAYS)) if r.collected_at else None,
    }


def trip_out(db: Session, t: Trip, trail: bool = True) -> dict:
    d = {"id": t.id, "mode": t.mode, "started_at": iso(t.started_at), "arrived_at": iso(t.arrived_at),
         "ended_at": iso(t.ended_at), "start": [t.start_lat, t.start_lng] if t.start_lat is not None else None,
         "planned_m": t.planned_m, "planned_s": t.planned_s, "travelled_m": t.travelled_m or 0,
         "last": [t.last_lat, t.last_lng] if t.last_lat is not None else None, "last_at": iso(t.last_at)}
    if trail:
        pts = list(db.execute(select(TripPoint.lat, TripPoint.lng).where(TripPoint.trip_id == t.id).order_by(TripPoint.id)))
        keep = max(1, len(pts) // 400)  # at most about 400 points on the map
        d["trail"] = [[round(a, 6), round(b, 6)] for i, (a, b) in enumerate(pts) if i % keep == 0 or i == len(pts) - 1]
    return d


def request_detail(db: Session, r: Request, full_phone: bool) -> dict:
    db.refresh(r)  # pick up the collector, partner and weights set in this request
    d = request_out(r, full_phone)
    t = db.scalar(select(Trip).where(Trip.request_id == r.id).order_by(Trip.id.desc()))
    d["trip"] = trip_out(db, t) if t else None
    d["collected_at_point"] = [r.collected_lat, r.collected_lng] if r.collected_lat is not None else None
    d["first_time"] = (db.scalar(select(func.count()).select_from(Request)
                                 .where(Request.household_id == r.household_id, Request.id < r.id)) or 0) == 0
    d["routings"] = [{"partner": x.partner.name, "routed_at": iso(x.routed_at), "response": x.response,
                      "reason": x.reason, "responded_at": iso(x.responded_at)}
                     for x in db.scalars(select(Routing).where(Routing.request_id == r.id).order_by(Routing.id))]
    d["assignments"] = [{"collector": a.collector.name, "scheduled_at": iso(a.scheduled_at), "comment": a.comment,
                         "created_at": iso(a.created_at)}
                        for a in db.scalars(select(Assignment).where(Assignment.request_id == r.id).order_by(Assignment.id))]
    d["notifications"] = [{"channel": n.channel, "to": n.recipient_type, "recipient": n.recipient if full_phone else S.mask_phone(n.recipient),
                           "body": n.body, "status": n.status, "at": iso(n.created_at)}
                          for n in db.scalars(select(Notification).where(Notification.request_id == r.id).order_by(Notification.id))]
    d["events"] = [{"at": iso(e.at), "actor": e.actor, "text": e.text}
                   for e in db.scalars(select(Event).where(Event.request_id == r.id).order_by(Event.id))]
    return d


def collector_stats(db: Session, c: Collector) -> dict:
    done = list(db.scalars(select(Request).where(Request.collector_id == c.id, Request.status.in_(("collected", "rated")))))
    ratings = list(db.scalars(select(Rating).where(Rating.collector_id == c.id)))
    p = [x.punctuality for x in ratings if x.punctuality]
    b = [x.behaviour for x in ratings if x.behaviour]
    upcoming = db.scalar(select(func.count()).select_from(Request).where(Request.collector_id == c.id, Request.status == "assigned")) or 0
    login = S.collector_login(db, c.id)
    return {
        "username": login.username if login else None, "can_sign_in": bool(login and login.active and c.active),
        "last_seen_at": iso(login.last_seen_at) if login else None,
        "photo": f"/api/collectors/{c.id}/photo" if c.photo else "",
        "id": c.id, "code": c.code, "name": c.name, "phone": c.phone, "address": c.address, "lat": c.lat, "lng": c.lng,
        "partner": {"id": c.partner.id, "name": c.partner.name},
        "zone_id": c.zone_id, "zone2_id": c.zone2_id, "id_verified": c.id_verified, "kit_issued": c.kit_issued,
        "joined_on": c.joined_on.isoformat(), "pickups": len(done), "kg": round(sum(r.total_kg or 0 for r in done), 1),
        "punctuality": round(sum(p) / len(p), 1) if p else None, "behaviour": round(sum(b) / len(b), 1) if b else None,
        "ratings": len(b), "upcoming": upcoming, "active": c.active,
    }


def partner_out(db: Session, p: Partner) -> dict:
    routed = list(db.scalars(select(Routing).where(Routing.partner_id == p.id)))
    open_now = db.scalar(select(func.count()).select_from(Request).where(Request.partner_id == p.id, Request.status.in_(("with_partner", "assigned")))) or 0
    done = db.scalar(select(func.count()).select_from(Request).where(Request.partner_id == p.id, Request.status.in_(("collected", "rated")))) or 0
    kg = db.scalar(select(func.sum(Request.total_kg)).where(Request.partner_id == p.id)) or 0
    ncol = db.scalar(select(func.count()).select_from(Collector).where(Collector.partner_id == p.id, Collector.active)) or 0
    return {"id": p.id, "code": p.code, "name": p.name, "kind": p.kind, "phone": p.phone, "address": p.address,
            "lat": p.lat, "lng": p.lng,
            "zones": [{"id": z.id, "no": z.no, "name": z.name} for z in p.zones],
            "materials": [m.name for m in p.materials],
            "routed": len(routed), "denied": sum(1 for r in routed if r.response == "denied"),
            "open": open_now, "collected": done, "kg": round(kg, 1), "collectors": ncol, "active": p.active,
            "zone_ids": [z.id for z in p.zones], "material_ids": [m.id for m in p.materials]}

# ---------------------------------------------------------------- reference data

@app.get("/api/meta")
def meta(db: Session = Depends(get_db)):
    return {
        "zones": [{"id": z.id, "no": z.no, "code": z.code, "name": z.name, "lat": z.lat, "lng": z.lng}
                  for z in db.scalars(select(Zone).order_by(Zone.no))],
        "materials": [{"id": m.id, "name": m.name, "paid": m.paid, "rate_per_kg": m.rate_per_kg}
                      for m in db.scalars(select(Material).order_by(Material.id))],
        "partners": [{"id": p.id, "code": p.code, "name": p.name} for p in db.scalars(select(Partner).order_by(Partner.id))],
        "seasons": SEASONS, "season_now": S.season_of(S.now().date()),
        "age_bands": bot.AGES[:-1], "genders": GENDERS, "languages": I.LANGS,
        "sections": ["General", "Clothes", "Festivals", "Paper and metal", "E-waste", "Reuse", "Rewards", "Habits"],
        "edit_days": S.EDIT_DAYS,
        "partner_kinds": ["DWCC", "Self-help group", "Waste-picker collective"],
        "deny_reasons": ["No collector free in time", "Outside our area", "We don't handle this waste", "Quantity too small", "Other"],
    }


@app.get("/api/help")
def help_articles(db: Session = Depends(get_db)):
    return [{"id": h.id, "title": h.title, "points": json.loads(h.points)} for h in db.scalars(select(HelpArticle).order_by(HelpArticle.id))]

# ---------------------------------------------------------------- MIS: dashboard

@app.get("/api/stats")
def stats(days: int = 30, zone: int | None = None, user: User = Depends(admin), db: Session = Depends(get_db)):
    S.refresh_late_alerts(db)
    at = S.now()
    since = at - timedelta(days=days)
    q = select(Request).where(Request.created_at >= since)
    if zone:
        q = q.where(Request.zone_id == zone)
    reqs = list(db.scalars(q))
    done = [r for r in reqs if r.status in ("collected", "rated")]
    buckets = {"<24h": 0, "24–48h": 0, "48–72h": 0, ">72h": 0}
    for r in done:
        h = (r.collected_at - r.created_at).total_seconds() / 3600
        buckets["<24h" if h < 24 else "24–48h" if h < 48 else "48–72h" if h < 72 else ">72h"] += 1
    zones = list(db.scalars(select(Zone).order_by(Zone.no)))
    by_zone = []
    for z in zones:
        zr = [r for r in reqs if r.zone_id == z.id]
        by_zone.append({"id": z.id, "no": z.no, "name": z.name, "lat": z.lat, "lng": z.lng, "requests": len(zr),
                        "pending": sum(1 for r in zr if r.status in S.OPEN),
                        "kg": round(sum(r.total_kg or 0 for r in zr), 1)})
    by_mat: dict[str, float] = {}
    for r in done:
        for w in r.weighed:
            by_mat[w.material.name] = by_mat.get(w.material.name, 0) + w.kg
    rated = [r.rating for r in reqs if r.rating and r.rating.behaviour]
    trend = []
    for i in range(min(days, 30) - 1, -1, -1):
        d = (at - timedelta(days=i)).date()
        trend.append({"date": d.isoformat(), "requests": sum(1 for r in reqs if r.created_at.date() == d)})
    convs = db.scalar(select(func.count(func.distinct(Message.household_id))).where(Message.direction == "in", Message.created_at >= since)) or 0
    msgs = db.scalar(select(func.count()).select_from(Message).where(Message.direction == "in", Message.created_at >= since)) or 0
    return {
        "days": days, "requests": len(reqs), "pending": sum(1 for r in reqs if r.status in S.OPEN),
        "new": sum(1 for r in reqs if r.status == "new"),
        "collected": len(done), "kg": round(sum(r.total_kg or 0 for r in done), 1),
        "late": sum(1 for r in reqs if S.late(r, at)),
        "on_time_pct": round(100 * sum(1 for r in done if not S.late(r, at)) / len(done)) if done else None,
        "buckets": buckets, "by_zone": by_zone,
        "by_material": sorted([{"name": k, "kg": round(v, 1)} for k, v in by_mat.items()], key=lambda x: -x["kg"]),
        "punctuality": round(sum(x.punctuality for x in rated) / len(rated), 1) if rated else None,
        "behaviour": round(sum(x.behaviour for x in rated) / len(rated), 1) if rated else None,
        "excellent_pct": round(100 * sum(1 for x in rated if x.behaviour == 5) / len(rated)) if rated else None,
        "households": convs, "messages": msgs, "trend": trend,
        # where the collectors are right now, for every open pickup (not only this period)
        "stages": {st: db.scalar(select(func.count()).select_from(Request).where(Request.status == "assigned", Request.stage == st)) or 0
                   for st in S.STAGES},
        "alerts": db.scalar(select(func.count()).select_from(Alert).where(Alert.acknowledged_at.is_(None))) or 0,
        "queries_open": db.scalar(select(func.count()).select_from(Query).where(Query.status == "open")) or 0,
    }


@app.get("/api/events")
def events(limit: int = 15, user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Event).order_by(Event.id.desc()).limit(limit))
    out = []
    for e in rows:
        code = db.scalar(select(Request.code).where(Request.id == e.request_id)) if e.request_id else None
        out.append({"at": iso(e.at), "actor": e.actor, "text": e.text, "request_id": e.request_id, "code": code})
    return out

# ---------------------------------------------------------------- MIS: requests

@app.get("/api/requests")
def list_requests(status: str = "", zone: int | None = None, partner: int | None = None, q: str = "",
                  user: User = Depends(admin), db: Session = Depends(get_db)):
    sel = select(Request).order_by(Request.created_at.desc())
    if status == "open":
        sel = sel.where(Request.status.in_(S.OPEN))
    elif status == "done":
        sel = sel.where(Request.status.in_(("collected", "rated")))
    elif status:
        sel = sel.where(Request.status == status)
    if zone:
        sel = sel.where(Request.zone_id == zone)
    if partner:
        sel = sel.where(Request.partner_id == partner)
    rows = [request_out(r) for r in db.scalars(sel.limit(300))]
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in f"{r['code']} {r['household']['name']} {r['address']} {r['zone']['name']}".lower()]
    if status == "open":  # oldest first, so the ones nearest the limit are on top
        rows.sort(key=lambda r: r["created_at"])
    return rows


@app.get("/api/requests/{rid}")
def get_request(rid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    d = request_detail(db, r, full_phone=False)
    # Partners to suggest: those covering the zone and the waste types first, then by current load.
    mats = {i.material_id for i in r.items}
    cands = []
    for p in db.scalars(select(Partner).where(Partner.active)):
        po = partner_out(db, p)
        po["covers_zone"] = any(z.id == r.zone_id for z in p.zones)
        po["covers_waste"] = mats <= {m.id for m in p.materials}
        po["denied_this"] = any(x["partner"] == p.name and x["response"] == "denied" for x in d["routings"])
        cands.append(po)
    cands.sort(key=lambda p: (not p["covers_zone"], not p["covers_waste"], p["denied_this"], p["open"]))
    d["partner_options"] = cands
    return d


def abort404():
    raise HTTPException(404, "Not found.")


class RouteIn(BaseModel):
    partner_id: int


@app.post("/api/requests/{rid}/route")
def route(rid: int, body: RouteIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    if r.status not in ("new", "with_partner"):
        raise HTTPException(400, "This request already has a collector.")
    target = db.get(Partner, body.partner_id)
    if not target or not target.active:
        raise HTTPException(400, "Choose an active partner.")
    if r.status == "with_partner":
        prev = S.open_routing(db, r)
        if prev:
            prev.response, prev.reason, prev.responded_at = "withdrawn", "Reassigned by the central team", S.now()
    S.route_to_partner(db, r, body.partner_id, user)
    for a in db.scalars(select(Alert).where(Alert.request_id == r.id, Alert.kind == "denied", Alert.acknowledged_at.is_(None))):
        a.acknowledged_at = S.now()
    db.commit()
    return request_detail(db, r, False)


class ReasonIn(BaseModel):
    reason: str


@app.post("/api/requests/{rid}/cancel")
def cancel(rid: int, body: ReasonIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    if r.status in ("collected", "rated", "cancelled"):
        raise HTTPException(400, "This request is already closed.")
    if r.collector_id:
        S.push(db, S.collector_login(db, r.collector_id), f"Pickup {r.code} cancelled", body.reason, r)
    S.reset_visit(db, r)
    r.status, r.cancel_reason = "cancelled", body.reason
    S.log(db, r, user.name, f"Cancelled: {body.reason}", kind="Request")
    lang = r.household.language
    S.bot_say(db, r.household, I.t(lang, "cancel_wa", code=r.code, reason=body.reason) + "\n\n" + I.t(lang, "type0"))
    db.commit()
    return request_detail(db, r, False)

# ---------------------------------------------------------------- MIS: alerts, partners, collectors, households

@app.get("/api/alerts")
def alerts(all: bool = False, user: User = Depends(admin), db: Session = Depends(get_db)):
    S.refresh_late_alerts(db)
    sel = select(Alert).order_by(Alert.created_at.desc())
    if not all:
        sel = sel.where(Alert.acknowledged_at.is_(None))
    out = []
    for a in db.scalars(sel.limit(200)):
        r = db.get(Request, a.request_id) if a.request_id else None
        out.append({"id": a.id, "kind": a.kind, "message": a.message, "created_at": iso(a.created_at),
                    "acknowledged_at": iso(a.acknowledged_at), "request_id": a.request_id,
                    "request_status": r.status if r else None})
    return out


@app.post("/api/alerts/{aid}/ack")
def ack(aid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    a = db.get(Alert, aid) or abort404()
    a.acknowledged_at = S.now()
    A.act(db, "Alert", f"Marked an alert as done: {a.message}", a.request_id)
    db.commit()
    return {"ok": True}


@app.post("/api/requests/{rid}/otp", summary="Send the household a new OTP (the old one stops working)")
def admin_new_otp(rid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    new_otp_or_400(db, r, user)
    return request_detail(db, r, False)


def new_otp_or_400(db: Session, r: Request, user: User):
    if r.status != "assigned" or r.stage == "assigned":
        raise HTTPException(400, "An OTP is sent once the collector has acknowledged the pickup.")
    S.resend_otp(db, r, user.name)
    db.commit()


def _can_view_request_photos(db: Session, user: User, r: Request) -> bool:
    if user.role == "superadmin":
        return True
    if user.role == "power":
        return allowed(db, user, "requests")
    if user.role == "partner":
        return r.partner_id == user.partner_id
    if user.role == "collector":
        return r.collector_id == user.collector_id
    return False


@app.get("/api/requests/{rid}/photos", tags=["Pickup requests"], summary="List household waste photos for a request")
def list_request_photos(rid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    return [photo_out(p) for p in r.photos]


@app.post("/api/requests/{rid}/photos", tags=["Pickup requests"], summary="Upload a household waste photo to a request")
def upload_request_photo(rid: int, file: UploadFile = File(...), user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    data, ext, mime = M.validate_upload(file)
    saved = M.save_private_image("households", f"hh-{r.household_id}", data, ext, mime)
    rp = RequestPhoto(request_id=r.id, household_id=r.household_id, created_at=S.now(), **saved)
    db.add(rp)
    r.has_photo = True
    S.log(db, r, user.name, "Added a household waste photo", kind="Request")
    db.commit()
    db.refresh(rp)
    return photo_out(rp)


@app.get("/api/requests/{rid}/photos/{pid}", tags=["Pickup requests"], summary="Fetch a household waste photo (authenticated)")
def get_request_photo(rid: int, pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    if not _can_view_request_photos(db, user, r):
        raise HTTPException(403, "You are not allowed to view photos for this request.")
    rp = db.get(RequestPhoto, pid)
    if not rp or rp.request_id != r.id:
        abort404()
    p = M.resolve_private_path(rp.path)
    if not p:
        raise HTTPException(404, "The photo file is missing on the server.")
    return FileResponse(p, media_type=rp.mime, headers={"X-Content-Type-Options": "nosniff"})


@app.delete("/api/requests/{rid}/photos/{pid}", tags=["Pickup requests"], summary="Delete a household waste photo")
def delete_request_photo(rid: int, pid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    rp = db.get(RequestPhoto, pid)
    if not rp or rp.request_id != r.id:
        abort404()
    M.delete_private_file(rp.path)
    db.delete(rp)
    db.flush()
    remaining = db.scalar(select(func.count()).select_from(RequestPhoto).where(RequestPhoto.request_id == r.id)) or 0
    r.has_photo = remaining > 0
    S.log(db, r, user.name, "Removed a household waste photo", kind="Request")
    db.commit()
    return {"ok": True}


@app.get("/api/partner/requests/{rid}/photos", tags=["Agency app"], summary="List household waste photos for my agency's request")
def partner_list_request_photos(rid: int, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    return [photo_out(p) for p in r.photos]


@app.get("/api/partners")
def partners(user: User = Depends(admin), db: Session = Depends(get_db)):
    return [partner_out(db, p) for p in db.scalars(select(Partner).order_by(Partner.id))]


@app.get("/api/partners/{pid}")
def partner_detail(pid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    p = db.get(Partner, pid) or abort404()
    d = partner_out(db, p)
    d["collector_list"] = [collector_stats(db, c) for c in db.scalars(select(Collector).where(Collector.partner_id == p.id).order_by(Collector.code))]
    d["coordinators"] = [u.name for u in db.scalars(select(User).where(User.partner_id == p.id))]
    d["denials"] = [{"code": db.get(Request, x.request_id).code, "reason": x.reason, "at": iso(x.responded_at)}
                    for x in db.scalars(select(Routing).where(Routing.partner_id == p.id, Routing.response == "denied").order_by(Routing.id.desc()))]
    return d


@app.get("/api/collectors")
def collectors(partner: int | None = None, user: User = Depends(admin), db: Session = Depends(get_db)):
    sel = select(Collector).order_by(Collector.code)
    if partner:
        sel = sel.where(Collector.partner_id == partner)
    return [collector_stats(db, c) for c in db.scalars(sel)]


@app.get("/api/households")
def households(q: str = "", user: User = Depends(admin), db: Session = Depends(get_db)):
    out = []
    for h in db.scalars(select(Household).order_by(Household.id.desc())):
        n = db.scalar(select(func.count()).select_from(Request).where(Request.household_id == h.id)) or 0
        a = db.scalar(select(func.count()).select_from(Answer).where(Answer.household_id == h.id)) or 0
        row = {"id": h.id, "code": h.code, "name": h.name or "New household", "phone": S.mask_phone(h.phone),
               "language": h.language, "age_band": h.age_band, "gender": h.gender,
               "lat": h.lat, "lng": h.lng, "location_verified_at": iso(h.location_verified_at),
               "zone": h.zone.name if h.zone else "", "requests": n, "answers": a,
               "questions_ok": bool(h.consent_questions_at) and not h.questions_opted_out,
               "since": iso(h.created_at)}
        if not q or q.lower() in f"{row['code']} {row['name']} {row['zone']}".lower():
            out.append(row)
    return out


@app.get("/api/households/{hid}")
def household(hid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = db.get(Household, hid) or abort404()
    return {
        "id": h.id, "code": h.code, "name": h.name, "phone": S.mask_phone(h.phone), "language": h.language,
        "age_band": h.age_band, "gender": h.gender, "address": h.address, "zone": h.zone.name if h.zone else "", "zone_id": h.zone_id,
        "lat": h.lat, "lng": h.lng, "location_address": h.location_address or "",
        "location_accuracy": h.location_accuracy, "location_verified_at": iso(h.location_verified_at),
        "dwelling": h.dwelling, "consent_service_at": iso(h.consent_service_at),
        "consent_questions_at": iso(h.consent_questions_at), "questions_opted_out": h.questions_opted_out,
        "persona": S.persona(db, h),
        "requests": [request_out(r) for r in db.scalars(select(Request).where(Request.household_id == h.id).order_by(Request.id.desc()))],
        "answers": [{"question": a.question.text, "answer": a.answer, "at": iso(a.answered_at),
                     "set": db.get(Send, a.send_id).question_set.name}
                    for a in db.scalars(select(Answer).where(Answer.household_id == h.id).order_by(Answer.id))],
        "sends": [{"set": s.question_set.name, "kind": s.question_set.kind, "sent_at": iso(s.sent_at), "status": s.status}
                  for s in db.scalars(select(Send).where(Send.household_id == h.id).order_by(Send.id))],
        "queries": [query_out(q) for q in db.scalars(select(Query).where(Query.household_id == h.id).order_by(Query.id.desc()))],
        "guardian_consent_at": iso(h.guardian_consent_at),
        "campaigns": [campaign_person(db, qs) for qs in db.scalars(
            select(QuestionSet).where(QuestionSet.kind == "campaign", QuestionSet.household_id == h.id).order_by(QuestionSet.id.desc()))],
    }

# ---------------------------------------------------------------- MIS: questionnaires

SEASONS = ["Winter", "Summer", "Monsoon", "Post-monsoon"]
GENDERS = ["Woman", "Man", "Other"]


def check_targeting(db: Session, gender: str, age_bands: list[str], season: str, festival_id: int | None):
    if gender not in ["Any", *GENDERS]:
        raise HTTPException(400, f"Unknown gender \"{gender}\". Use Any, {', '.join(GENDERS)}.")
    bad = [b for b in age_bands if b not in bot.AGES[:-1]]
    if bad:
        raise HTTPException(400, f"Unknown age group: {', '.join(bad)}.")
    if season not in ["Any", *SEASONS]:
        raise HTTPException(400, f"Unknown season \"{season}\". Use Any, {', '.join(SEASONS)}.")
    if festival_id is not None and not db.get(Festival, festival_id):
        raise HTTPException(400, "That festival or event isn't in the calendar.")


class QuestionIn(BaseModel):
    text: str
    options: list[str]
    trait: str = ""
    gender: str = "Any"
    age_bands: list[str] = []
    season: str = "Any"
    festival_id: int | None = None
    active: bool = True
    section: str = "General"
    translations: dict = {}


def question_out(q: Question) -> dict:
    return {"id": q.id, "text": q.text, "options": json.loads(q.options), "trait": q.trait,
            "gender": q.gender, "age_bands": [] if q.age_bands == "Any" else [b.strip() for b in q.age_bands.split(",")],
            "season": q.season, "festival_id": q.festival_id, "festival": q.festival.name if q.festival else None,
            "active": q.active, "section": q.section, "translations": json.loads(q.translations or "{}")}


def apply_question(db: Session, q: Question, body: QuestionIn):
    opts = [o.strip() for o in body.options if o.strip()]
    if len(body.text.strip()) < 5 or len(opts) < 2:
        raise HTTPException(400, "Write the question and at least two answer choices.")
    check_targeting(db, body.gender or "Any", body.age_bands, body.season or "Any", body.festival_id)
    q.text, q.options, q.trait = body.text.strip(), json.dumps(opts), body.trait.strip()
    q.gender, q.season = body.gender or "Any", body.season or "Any"
    q.age_bands = ", ".join(body.age_bands) if body.age_bands else "Any"
    q.festival_id, q.active, q.section = body.festival_id, body.active, body.section or "General"
    clean = {}
    for lang, tr in (body.translations or {}).items():
        text, choices = (tr.get("text") or "").strip(), [o.strip() for o in tr.get("options", []) if o.strip()]
        if lang in I.LANGS and lang != "English" and (text or choices):
            if not text or len(choices) != len(opts):
                raise HTTPException(400, f"The {lang} translation needs the question and all {len(opts)} answer choices, "
                                         "in the same order as English. Leave it empty to skip that language.")
            clean[lang] = {"text": text, "options": choices}
    q.translations = json.dumps(clean, ensure_ascii=False)


@app.get("/api/questions")
def questions(user: User = Depends(admin), db: Session = Depends(get_db)):
    out = []
    for q in db.scalars(select(Question).order_by(Question.id)):
        d = question_out(q)
        d["answers"] = db.scalar(select(func.count()).select_from(Answer).where(Answer.question_id == q.id)) or 0
        d["in_sets"] = db.scalar(select(func.count()).select_from(SetQuestion).where(SetQuestion.question_id == q.id)) or 0
        out.append(d)
    return out


@app.post("/api/questions")
def add_question(body: QuestionIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    q = Question()
    apply_question(db, q, body)
    db.add(q)
    db.commit()
    db.refresh(q)
    return question_out(q)


@app.put("/api/questions/{qid}")
def edit_question(qid: int, body: QuestionIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    q = db.get(Question, qid) or abort404()
    apply_question(db, q, body)
    db.commit()
    db.refresh(q)
    return question_out(q)


class SetIn(BaseModel):
    name: str
    gender: str = "Any"
    age_bands: list[str] = []
    season: str = "Any"
    festival_id: int | None = None
    needs_question_id: int | None = None
    needs_answer: str = ""
    gap_days: int = 14
    status: str = "draft"
    question_ids: list[int]


def set_out(db: Session, s: QuestionSet) -> dict:
    sends = list(db.scalars(select(Send).where(Send.set_id == s.id)))
    needs = db.get(Question, s.needs_question_id) if s.needs_question_id else None
    return {
        "id": s.id, "name": s.name, "gender": s.gender,
        "age_bands": [] if s.age_bands == "Any" else [b.strip() for b in s.age_bands.split(",")],
        "season": s.season, "festival": {"id": s.festival.id, "name": s.festival.name} if s.festival else None,
        "festival_id": s.festival_id, "needs_question_id": s.needs_question_id,
        "needs_question": needs.text if needs else None, "needs_answer": s.needs_answer,
        "gap_days": s.gap_days, "status": s.status, "created_at": iso(s.created_at),
        "questions": [question_out(x.question) for x in s.questions],
        "sent": len(sends), "completed": sum(1 for x in sends if x.status == "completed"),
    }


@app.get("/api/sets")
def sets(user: User = Depends(admin), db: Session = Depends(get_db)):
    return [set_out(db, s) for s in db.scalars(select(QuestionSet).where(QuestionSet.kind == "fixed").order_by(QuestionSet.id.desc()))]


def apply_set(s: QuestionSet, body: SetIn):
    if not body.name.strip() or not body.question_ids:
        raise HTTPException(400, "Give the set a name and at least one question.")
    s.name, s.gender, s.season = body.name.strip(), body.gender or "Any", body.season or "Any"
    s.age_bands = ", ".join(body.age_bands) if body.age_bands else "Any"
    s.festival_id, s.needs_question_id = body.festival_id, body.needs_question_id
    s.needs_answer, s.gap_days, s.status = body.needs_answer, max(1, body.gap_days), body.status
    s.questions.clear()
    for i, qid in enumerate(body.question_ids):
        s.questions.append(SetQuestion(question_id=qid, position=i))


@app.post("/api/sets")
def add_set(body: SetIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    s = QuestionSet(created_at=S.now())
    apply_set(s, body)
    db.add(s)
    db.commit()
    return set_out(db, s)


@app.put("/api/sets/{sid}")
def edit_set(sid: int, body: SetIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    s = db.get(QuestionSet, sid) or abort404()
    apply_set(s, body)
    db.commit()
    return set_out(db, s)


@app.get("/api/sets/{sid}/preview")
def preview_set(sid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    s = db.get(QuestionSet, sid) or abort404()
    ok, why = [], {}
    for hh in db.scalars(select(Household)):
        good, reason = S.eligible(db, s, hh, S.now())
        if good:
            ok.append(hh.name or hh.code)
        else:
            why[reason] = why.get(reason, 0) + 1
    return {"eligible": len(ok), "names": ok[:12], "skipped": why}


@app.post("/api/sets/{sid}/send")
def send(sid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    s = db.get(QuestionSet, sid) or abort404()
    if s.status != "active":
        s.status = "active"
    return S.send_set(db, s)


class FestivalIn(BaseModel):
    name: str
    starts_on: str
    ends_on: str


@app.get("/api/festivals")
def festivals(db: Session = Depends(get_db)):
    today = S.now().date()
    return [{"id": f.id, "name": f.name, "starts_on": f.starts_on.isoformat(), "ends_on": f.ends_on.isoformat(),
             "on_now": f.starts_on <= today <= f.ends_on}
            for f in db.scalars(select(Festival).order_by(Festival.starts_on))]


@app.post("/api/festivals")
def add_festival(body: FestivalIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    a, b = datetime.fromisoformat(body.starts_on).date(), datetime.fromisoformat(body.ends_on).date()
    if not body.name.strip() or b < a:
        raise HTTPException(400, "Give the festival a name and an end date on or after the start date.")
    db.add(Festival(name=body.name.strip(), starts_on=a, ends_on=b))
    db.commit()
    return festivals(db)


@app.delete("/api/festivals/{fid}")
def delete_festival(fid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    f = db.get(Festival, fid) or abort404()
    if db.scalar(select(QuestionSet).where(QuestionSet.festival_id == fid)):
        raise HTTPException(400, "A question set uses this festival. Change that set first.")
    db.delete(f)
    db.commit()
    return festivals(db)

# ---------------------------------------------------------------- MIS: personalised question sets

def persona_brief(h: Household) -> dict:
    return {"id": h.id, "code": h.code, "name": h.name or "New household", "age_band": h.age_band, "gender": h.gender,
            "zone": h.zone.name if h.zone else ""}


@app.get("/api/personal/preview")
def personal_preview(gap_days: int = 14, max_q: int = 3, household_id: int | None = None,
                     user: User = Depends(admin), db: Session = Depends(get_db)):
    at = S.now()
    sel = select(Household).order_by(Household.id)
    if household_id:
        sel = sel.where(Household.id == household_id)
    rows, skipped = [], {}
    for hh in db.scalars(sel):
        picks, why = S.personal_pick(db, hh, at, max(1, gap_days), max(1, min(max_q, 5)))
        if picks:
            rows.append({"household": persona_brief(hh),
                         "questions": [{"id": q.id, "text": q.text, "why": w} for q, w in picks]})
        else:
            skipped[why] = skipped.get(why, 0) + 1
    fest = S.festival_on(db, at.date())
    return {"season": S.season_of(at.date()), "festival": fest.name if fest else None,
            "eligible": len(rows), "rows": rows, "skipped": skipped}


class PersonalIn(BaseModel):
    gap_days: int = 14
    max_q: int = 3
    household_ids: list[int] = []


@app.post("/api/personal/send")
def personal_send(body: PersonalIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    sel = select(Household).order_by(Household.id)
    if body.household_ids:
        sel = sel.where(Household.id.in_(body.household_ids))
    return S.send_personal(db, list(db.scalars(sel)), max(1, body.gap_days), max(1, min(body.max_q, 5)))


@app.get("/api/personal/history")
def personal_history(user: User = Depends(admin), db: Session = Depends(get_db)):
    out = []
    sel = (select(Send).join(QuestionSet, QuestionSet.id == Send.set_id)
           .where(QuestionSet.kind == "personal").order_by(Send.id.desc()).limit(100))
    for s in db.scalars(sel):
        n = db.scalar(select(func.count()).select_from(Answer).where(Answer.send_id == s.id)) or 0
        out.append({"household": persona_brief(s.household), "sent_at": iso(s.sent_at), "status": s.status,
                    "questions": [x.question.text for x in s.question_set.questions], "answers": n})
    return out


@app.get("/api/responses")
def responses(question_id: int | None = None, gender: str = "", age_band: str = "", season: str = "", kind: str = "",
              user: User = Depends(admin), db: Session = Depends(get_db)):
    sel = select(Answer).order_by(Answer.id.desc())
    if question_id:
        sel = sel.where(Answer.question_id == question_id)
    rows = []
    for a in db.scalars(sel):
        hh = db.get(Household, a.household_id)
        snd = db.get(Send, a.send_id)
        r = {"question_id": a.question_id, "question": a.question.text, "answer": a.answer, "at": iso(a.answered_at),
             "season": S.season_of(a.answered_at.date()), "set": snd.question_set.name, "kind": snd.question_set.kind,
             "household": persona_brief(hh)}
        if gender and hh.gender != gender:
            continue
        if age_band and hh.age_band != age_band:
            continue
        if season and r["season"] != season:
            continue
        if kind and r["kind"] != kind:
            continue
        rows.append(r)
    summary = {}
    for r in rows:
        q = summary.setdefault(r["question_id"], {"id": r["question_id"], "text": r["question"], "total": 0,
                                                   "counts": {}, "by_gender": {}, "by_age": {}})
        q["total"] += 1
        q["counts"][r["answer"]] = q["counts"].get(r["answer"], 0) + 1
        g = r["household"]["gender"] or "Not given"
        b = r["household"]["age_band"] or "Not given"
        q["by_gender"].setdefault(g, {}).setdefault(r["answer"], 0)
        q["by_gender"][g][r["answer"]] += 1
        q["by_age"].setdefault(b, {}).setdefault(r["answer"], 0)
        q["by_age"][b][r["answer"]] += 1
    for q in summary.values():
        q["options"] = json.loads(db.get(Question, q["id"]).options)
    return {"total": len(rows), "households": len({r["household"]["id"] for r in rows}),
            "questions": sorted(summary.values(), key=lambda q: -q["total"]), "answers": rows[:200]}

# ---------------------------------------------------------------- MIS: questions from households

def query_out(q: Query, full: bool = False) -> dict:
    d = {"id": q.id, "code": q.code, "text": q.text, "topic": q.topic, "status": q.status,
         "created_at": iso(q.created_at), "answered_at": iso(q.answered_at), "closed_at": iso(q.closed_at),
         "household": {**persona_brief(q.household), "phone": S.mask_phone(q.household.phone),
                       "language": q.household.language},
         "replies": [{"author": r.author, "body": r.body, "at": iso(r.created_at), "from_household": r.from_household}
                     for r in q.replies]}
    return d


@app.get("/api/queries")
def queries(status: str = "open", user: User = Depends(admin), db: Session = Depends(get_db)):
    sel = select(Query).order_by(Query.created_at.desc())
    if status != "all":
        sel = sel.where(Query.status == status)
    rows = [query_out(q) for q in db.scalars(sel.limit(300))]
    if status == "open":
        rows.sort(key=lambda q: q["created_at"])  # waiting longest first
    counts = {k: db.scalar(select(func.count()).select_from(Query).where(Query.status == k)) or 0
              for k in ("open", "answered", "closed")}
    return {"rows": rows, "counts": counts}


@app.get("/api/queries/{qid}")
def get_query(qid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    q = db.get(Query, qid) or abort404()
    d = query_out(q)
    d["recent_requests"] = [request_out(r) for r in db.scalars(select(Request).where(Request.household_id == q.household_id)
                                                                 .order_by(Request.id.desc()).limit(3))]
    d["persona"] = S.persona(db, q.household)
    return d


class ReplyIn(BaseModel):
    text: str
    close: bool = False


@app.post("/api/queries/{qid}/reply")
def reply(qid: int, body: ReplyIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    q = db.get(Query, qid) or abort404()
    if len(body.text.strip()) < 2:
        raise HTTPException(400, "Write a reply first.")
    S.reply_query(db, q, user.name, body.text, body.close)
    db.commit()
    return get_query(qid, user, db)


@app.post("/api/queries/{qid}/close")
def close_query(qid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    q = db.get(Query, qid) or abort404()
    q.status, q.closed_at = "closed", S.now()
    db.commit()
    return get_query(qid, user, db)


@app.get("/api/faqs")
def faqs(user: User = Depends(admin)):
    labels = ["What we don't collect", "How waste is recycled", "Payment and rates", "When we collect"]
    return [{"title": t, "text": I.t("English", key)} for t, (_, key) in zip(labels, bot.FAQ)]

# ---------------------------------------------------------------- collected weights: corrections within a week

class WeighItem(BaseModel):
    material_id: int
    kg: float


class CorrectIn(BaseModel):
    items: list[WeighItem]


def checked_weights(db: Session, items) -> list[tuple[int, float]]:
    """Weights in kg per waste type, checked: known types, nothing negative or absurd, at least one above 0."""
    known = {m.id for m in db.scalars(select(Material))}
    total: dict[int, float] = {}
    for i in items:
        if i.material_id not in known:
            raise HTTPException(400, f"Unknown waste type ({i.material_id}).")
        if i.kg < 0:
            raise HTTPException(400, "A weight can't be negative.")
        if i.kg > 1000:
            raise HTTPException(400, "A weight over 1,000 kg looks wrong. Check the number.")
        total[i.material_id] = round(total.get(i.material_id, 0) + i.kg, 2)
    if sum(total.values()) <= 0:
        raise HTTPException(400, "Enter the weight of at least one type of waste.")
    return list(total.items())


def apply_correction(db: Session, r: Request, body: CorrectIn, who: str):
    if r.status not in ("collected", "rated") or not r.collected_at:
        raise HTTPException(400, "This pickup hasn't been collected yet, so there is nothing to correct.")
    if not S.can_correct(r):
        raise HTTPException(400, f"Weights can only be corrected for {S.EDIT_DAYS} days after collection.")
    S.correct_collected(db, r, checked_weights(db, body.items), who)
    db.commit()


@app.put("/api/requests/{rid}/collected")
def admin_correct(rid: int, body: CorrectIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Request, rid) or abort404()
    apply_correction(db, r, body, user.name)
    return request_detail(db, r, False)

# ---------------------------------------------------------------- MIS: campaigns

class CampaignIn(BaseModel):
    name: str
    season: str = "Any"
    festival_id: int | None = None
    starts_on: str
    ends_on: str
    max_questions: int = 4
    gap_days: int = 7


def campaign_person(db: Session, qs: QuestionSet) -> dict:
    hh = db.get(Household, qs.household_id)
    snd = db.scalar(select(Send).where(Send.set_id == qs.id))
    answers = {a.question_id: a.answer for a in db.scalars(select(Answer).where(Answer.send_id == snd.id))} if snd else {}
    return {
        "set_id": qs.id, "campaign_id": qs.campaign_id, "campaign": qs.name, "household": persona_brief(hh),
        "language": hh.language, "status": snd.status if snd else "planned", "sent_at": iso(snd.sent_at) if snd else None,
        "questions": [{"id": sq.id, "question_id": sq.question_id, "position": i + 1, "text": sq.question.text,
                       "section": sq.question.section, "why": [w for w in sq.why.split(", ") if w] or ["Everyone"],
                       "answer": answers.get(sq.question_id)} for i, sq in enumerate(qs.questions)],
    }


def campaign_out(db: Session, c: Campaign, full: bool = False) -> dict:
    sets = list(db.scalars(select(QuestionSet).where(QuestionSet.campaign_id == c.id).order_by(QuestionSet.household_id)))
    people = [campaign_person(db, qs) for qs in sets]
    d = {"id": c.id, "name": c.name, "season": c.season, "festival_id": c.festival_id,
         "festival": c.festival.name if c.festival else None, "starts_on": c.starts_on.isoformat(),
         "ends_on": c.ends_on.isoformat(), "max_questions": c.max_questions, "gap_days": c.gap_days,
         "status": c.status, "created_by": c.created_by, "created_at": iso(c.created_at), "launched_at": iso(c.launched_at),
         "people": len(people), "completed": sum(1 for p in people if p["status"] == "completed"),
         "answers": sum(1 for p in people for q in p["questions"] if q["answer"]),
         "distinct_sequences": len({tuple(q["question_id"] for q in p["questions"]) for p in people})}
    if full:
        d["plan"] = people
        counts: dict[int, dict] = {}
        for p in people:
            for q in p["questions"]:
                row = counts.setdefault(q["question_id"], {"question_id": q["question_id"], "text": q["text"],
                                                           "section": q["section"], "people": 0, "answers": {}})
                row["people"] += 1
                if q["answer"]:
                    row["answers"][q["answer"]] = row["answers"].get(q["answer"], 0) + 1
        d["by_question"] = sorted(counts.values(), key=lambda r: -r["people"])
        planned = {qs.household_id for qs in sets}
        skipped: dict[str, int] = {}
        left_out = []
        if c.status != "launched":
            for hh in db.scalars(select(Household).order_by(Household.name)):
                if hh.id not in planned:
                    _, why = S.campaign_pick(db, c, hh, S.now())
                    why = why or "left out of this campaign"
                    skipped[why] = skipped.get(why, 0) + 1
                    left_out.append({"household": persona_brief(hh), "reason": why})
        d["skipped"] = skipped
        d["left_out"] = left_out
    return d


def apply_campaign(db: Session, c: Campaign, body: CampaignIn):
    a, b = datetime.fromisoformat(body.starts_on).date(), datetime.fromisoformat(body.ends_on).date()
    if not body.name.strip():
        raise HTTPException(400, "Give the campaign a name.")
    if b < a:
        raise HTTPException(400, "The end date must be on or after the start date.")
    check_targeting(db, "Any", [], body.season or "Any", body.festival_id)
    if not 1 <= body.max_questions <= 8:
        raise HTTPException(400, "Ask between 1 and 8 questions per person.")
    if not 0 <= body.gap_days <= 365:
        raise HTTPException(400, "The gap since a person's last questions must be 0 to 365 days.")
    c.name, c.season, c.festival_id = body.name.strip(), body.season or "Any", body.festival_id
    c.starts_on, c.ends_on = a, b
    c.max_questions, c.gap_days = max(1, min(body.max_questions, 8)), max(0, body.gap_days)


@app.get("/api/campaigns")
def campaigns(user: User = Depends(admin), db: Session = Depends(get_db)):
    return [campaign_out(db, c) for c in db.scalars(select(Campaign).order_by(Campaign.id.desc()))]


@app.post("/api/campaigns")
def add_campaign(body: CampaignIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = Campaign(created_by=user.name, created_at=S.now(), status="draft")
    apply_campaign(db, c, body)
    db.add(c)
    db.commit()
    S.plan_campaign(db, c)
    return campaign_out(db, c, full=True)


def campaign_or_404(db, cid) -> Campaign:
    return db.get(Campaign, cid) or abort404()


@app.get("/api/campaigns/{cid}")
def get_campaign(cid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    return campaign_out(db, campaign_or_404(db, cid), full=True)


@app.put("/api/campaigns/{cid}")
def edit_campaign(cid: int, body: CampaignIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = campaign_or_404(db, cid)
    if c.status == "launched":
        raise HTTPException(400, "This campaign has been launched and can't be changed.")
    apply_campaign(db, c, body)
    db.commit()
    S.plan_campaign(db, c)
    return campaign_out(db, c, full=True)


@app.post("/api/campaigns/{cid}/plan")
def replan(cid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = campaign_or_404(db, cid)
    if c.status == "launched":
        raise HTTPException(400, "This campaign has been launched.")
    S.plan_campaign(db, c)
    return campaign_out(db, c, full=True)


@app.post("/api/campaigns/{cid}/launch")
def launch(cid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = campaign_or_404(db, cid)
    if c.status == "launched":
        raise HTTPException(400, "This campaign has already been launched.")
    res = S.launch_campaign(db, c)
    return {**campaign_out(db, c, full=True), "sent": res["sent"]}


def draft_set(db, cid, sid) -> QuestionSet:
    qs = db.get(QuestionSet, sid)
    if not qs or qs.campaign_id != cid:
        abort404()
    if db.scalar(select(Send).where(Send.set_id == qs.id)):
        raise HTTPException(400, "This person's questions have already been sent.")
    return qs


@app.delete("/api/campaigns/{cid}/people/{sid}")
def exclude_person(cid: int, sid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    db.delete(draft_set(db, cid, sid))
    db.commit()
    return campaign_out(db, campaign_or_404(db, cid), full=True)


@app.delete("/api/campaigns/{cid}/people/{sid}/questions/{qid}")
def remove_question(cid: int, sid: int, qid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    qs = draft_set(db, cid, sid)
    qs.questions = [sq for sq in qs.questions if sq.id != qid]
    for i, sq in enumerate(qs.questions):
        sq.position = i
    db.commit()
    return campaign_out(db, campaign_or_404(db, cid), full=True)


@app.post("/api/campaigns/{cid}/people/{sid}/questions/{qid}/swap")
def swap_question(cid: int, sid: int, qid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Replace one question in a person's plan with the next one that suits them."""
    c, qs = campaign_or_404(db, cid), draft_set(db, cid, sid)
    hh = db.get(Household, qs.household_id)
    sq = next((x for x in qs.questions if x.id == qid), None) or abort404()
    used = {x.question_id for x in qs.questions}
    answered = set(db.scalars(select(Answer.question_id).where(Answer.household_id == hh.id)))
    for q in db.scalars(select(Question).where(Question.active).order_by(Question.id)):
        if q.id in used or q.id in answered:
            continue
        why = S.campaign_fit(q, hh, c)
        if why is not None:
            sq.question_id, sq.why = q.id, ", ".join(why or ["Everyone"])
            db.commit()
            return campaign_out(db, c, full=True)
    raise HTTPException(400, "No other question suits this person.")

# ---------------------------------------------------------------- MIS: document library (admins only)

DOCS = BASE_DIR / "documents"
DOCS.mkdir(exist_ok=True)
DOC_MAX_BYTES = 25 * 1024 * 1024
DOC_TYPES = {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".csv", ".xls", ".xlsx", ".ods",
             ".ppt", ".pptx", ".odp", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".tif", ".tiff"}


def store_file(file: UploadFile) -> dict:
    """Check and save an upload. Returns its details. No video or audio; at most 25 MB."""
    # Keep only the last part of the name, whether the browser used / or \\ as separators.
    name = (file.filename or "file").replace("\\", "/").rsplit("/", 1)[-1].strip()[:200] or "file"
    ext = Path(name).suffix.lower()
    # The type comes from the extension, not from what the browser claims.
    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if (file.content_type or "").startswith(("video/", "audio/")) or mime.startswith(("video/", "audio/")) or ext not in DOC_TYPES:
        raise HTTPException(400, "This file type isn't allowed. Upload Word, PDF, Excel, PowerPoint, text or image "
                                 "files. Video and audio aren't accepted.")
    data = file.file.read(DOC_MAX_BYTES + 1)
    if len(data) > DOC_MAX_BYTES:
        raise HTTPException(400, "The file is larger than 25 MB.")
    if not data:
        raise HTTPException(400, "The file is empty.")
    stored = f"{secrets.token_hex(12)}{ext}"
    (DOCS / stored).write_bytes(data)
    return {"filename": name, "mime": mime, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "stored_name": stored}


def check_doc_title(title: str):
    if not title.strip():
        raise HTTPException(400, "Give the document a title.")
    if len(title.strip()) > 200:
        raise HTTPException(400, "Keep the title under 200 characters. Put the rest in the description.")


def doc_event(db, d: Document, user: User, action: str):
    db.add(DocumentEvent(document_id=d.id, at=S.now(), actor=user.name, action=action))


def doc_out(db: Session, d: Document, full: bool = False) -> dict:
    out = {"id": d.id, "title": d.title, "description": d.description, "status": d.status, "filename": d.filename,
           "mime": d.mime, "size": d.size, "sha256": d.sha256, "version": d.version, "created_by": d.created_by,
           "created_at": iso(d.created_at), "updated_at": iso(d.updated_at), "published_at": iso(d.published_at),
           "deleted_at": iso(d.deleted_at)}
    if full:
        out["versions"] = [{"version": v.version, "filename": v.filename, "size": v.size, "sha256": v.sha256,
                            "uploaded_by": v.uploaded_by, "uploaded_at": iso(v.uploaded_at)} for v in d.versions]
        out["history"] = [{"at": iso(e.at), "actor": e.actor, "action": e.action}
                          for e in db.scalars(select(DocumentEvent).where(DocumentEvent.document_id == d.id).order_by(DocumentEvent.id.desc()))]
        out["duplicates"] = [x.title for x in db.scalars(select(Document).where(Document.sha256 == d.sha256, Document.id != d.id,
                                                                                Document.deleted_at.is_(None)))]
    return out


@app.get("/api/documents")
def documents(status: str = "", deleted: bool = False, user: User = Depends(admin), db: Session = Depends(get_db)):
    sel = select(Document).order_by(Document.updated_at.desc())
    sel = sel.where(Document.deleted_at.is_not(None)) if deleted else sel.where(Document.deleted_at.is_(None))
    if status:
        sel = sel.where(Document.status == status)
    rows = [doc_out(db, d) for d in db.scalars(sel)]
    counts = {"draft": 0, "published": 0, "deleted": 0}
    for d in db.scalars(select(Document)):
        counts["deleted" if d.deleted_at else d.status] += 1
    return {"rows": rows, "counts": counts}


@app.post("/api/documents")
def upload_document(title: str = Form(""), description: str = Form(""), status: str = Form("draft"),
                    file: UploadFile | None = File(None), user: User = Depends(admin), db: Session = Depends(get_db)):
    check_doc_title(title)
    if file is None:
        raise HTTPException(400, "Choose a file to upload.")
    info = store_file(file)
    at = S.now()
    d = Document(title=title.strip(), description=description.strip(), status="published" if status == "published" else "draft",
                 version=1, created_by=user.name, created_at=at, updated_at=at,
                 published_at=at if status == "published" else None, **info)
    d.versions.append(DocumentVersion(version=1, uploaded_by=user.name, uploaded_at=at, **info))
    db.add(d)
    db.flush()
    doc_event(db, d, user, f"Uploaded {info['filename']} as {d.status}")
    db.commit()
    return doc_out(db, d, full=True)


def doc_or_404(db, did) -> Document:
    return db.get(Document, did) or abort404()


@app.get("/api/documents/ai-ready")
def ai_ready(user: User = Depends(admin), db: Session = Depends(get_db)):
    """For the later knowledge-base step: published, undeleted documents and when they last changed."""
    return [{"id": d.id, "title": d.title, "version": d.version, "sha256": d.sha256, "mime": d.mime, "updated_at": iso(d.updated_at)}
            for d in db.scalars(select(Document).where(Document.status == "published", Document.deleted_at.is_(None)))]


@app.get("/api/documents/{did}")
def get_document(did: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    return doc_out(db, doc_or_404(db, did), full=True)


class DocIn(BaseModel):
    title: str
    description: str = ""


@app.put("/api/documents/{did}")
def edit_document(did: int, body: DocIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    d = doc_or_404(db, did)
    check_doc_title(body.title)
    changed = [x for x, old, new in (("title", d.title, body.title.strip()), ("description", d.description, body.description.strip()))
               if (old or "") != new]
    if not changed:
        return doc_out(db, d, full=True)
    d.title, d.description, d.updated_at = body.title.strip(), body.description.strip(), S.now()
    doc_event(db, d, user, f"Edited the {' and '.join(changed)}")
    db.commit()
    return doc_out(db, d, full=True)


@app.post("/api/documents/{did}/file")
def replace_file(did: int, file: UploadFile = File(...), user: User = Depends(admin), db: Session = Depends(get_db)):
    d = doc_or_404(db, did)
    info = store_file(file)
    d.version += 1
    d.versions.append(DocumentVersion(version=d.version, uploaded_by=user.name, uploaded_at=S.now(), **info))
    for k, v in info.items():
        setattr(d, k, v)
    d.updated_at = S.now()
    doc_event(db, d, user, f"Replaced the file with {info['filename']} (version {d.version})")
    db.commit()
    return doc_out(db, d, full=True)


@app.post("/api/documents/{did}/status")
def set_doc_status(did: int, body: dict, user: User = Depends(admin), db: Session = Depends(get_db)):
    d = doc_or_404(db, did)
    new = "published" if body.get("status") == "published" else "draft"
    if new != d.status:
        d.status, d.updated_at = new, S.now()
        d.published_at = S.now() if new == "published" else None
        doc_event(db, d, user, "Published" if new == "published" else "Moved to draft")
        db.commit()
    return doc_out(db, d, full=True)


@app.delete("/api/documents/{did}")
def delete_document(did: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    d = doc_or_404(db, did)
    d.deleted_at = S.now()
    doc_event(db, d, user, "Deleted (can be restored)")
    db.commit()
    return {"ok": True}


@app.post("/api/documents/{did}/restore")
def restore_document(did: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    d = doc_or_404(db, did)
    d.deleted_at = None
    d.updated_at = S.now()
    doc_event(db, d, user, "Restored")
    db.commit()
    return doc_out(db, d, full=True)


@app.get("/api/documents/{did}/download")
def download_document(did: int, version: int | None = None, user: User = Depends(admin), db: Session = Depends(get_db)):
    d = doc_or_404(db, did)
    v = next((x for x in d.versions if x.version == version), None) if version else None
    stored, name, mime = (v.stored_name, v.filename, v.mime) if v else (d.stored_name, d.filename, d.mime)
    path = DOCS / stored
    if not path.exists():
        raise HTTPException(404, "The file is missing on the server.")
    # Always a download, and the browser must not guess another type (e.g. run a script inside an SVG).
    return FileResponse(path, media_type=mime, filename=name, headers={"X-Content-Type-Options": "nosniff"})

# ---------------------------------------------------------------- partner app

def my_request(db: Session, rid: int, user: User) -> Request:
    r = db.get(Request, rid)
    if not r or r.partner_id != user.partner_id:
        raise HTTPException(404, "This request is not with your organisation.")
    return r


@app.get("/api/partner/summary")
def partner_summary(user: User = Depends(partner_user), db: Session = Depends(get_db)):
    pid = user.partner_id
    base = select(func.count()).select_from(Request).where(Request.partner_id == pid)
    done = list(db.scalars(select(Request).where(Request.partner_id == pid, Request.status.in_(("collected", "rated")))))
    ratings = [r.rating for r in done if r.rating and r.rating.behaviour]
    return {
        "partner": user_out(user)["partner"],
        "new": db.scalar(base.where(Request.status == "with_partner")) or 0,
        "assigned": db.scalar(base.where(Request.status == "assigned")) or 0,
        "waiting_ack": db.scalar(base.where(Request.status == "assigned", Request.stage == "assigned")) or 0,
        "on_the_way": db.scalar(base.where(Request.status == "assigned", Request.stage.in_(("on_the_way", "arrived")))) or 0,
        "collected": len(done), "kg": round(sum(r.total_kg or 0 for r in done), 1),
        "collectors": db.scalar(select(func.count()).select_from(Collector).where(Collector.partner_id == pid, Collector.active)) or 0,
        "punctuality": round(sum(r.punctuality for r in ratings) / len(ratings), 1) if ratings else None,
        "behaviour": round(sum(r.behaviour for r in ratings) / len(ratings), 1) if ratings else None,
    }


@app.get("/api/partner/requests")
def partner_requests(scope: str = "open", q: str = "", user: User = Depends(partner_user), db: Session = Depends(get_db)):
    sel = select(Request).where(Request.partner_id == user.partner_id)
    if scope == "new":
        sel = sel.where(Request.status == "with_partner")
    elif scope == "assigned":
        sel = sel.where(Request.status == "assigned")
    elif scope == "done":
        sel = sel.where(Request.status.in_(("collected", "rated")))
    else:
        sel = sel.where(Request.status.in_(("with_partner", "assigned")))
    rows = [request_out(r, full_phone=True) for r in db.scalars(sel.order_by(Request.created_at.desc()))]
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in f"{r['code']} {r['household']['name']} {r['address']} {r['zone']['name']} {(r['collector'] or {}).get('name', '')}".lower()]
    if scope in ("open", "new"):
        rows.sort(key=lambda r: (r["status"] != "with_partner", r["created_at"]))
    return rows


@app.get("/api/partner/requests/{rid}")
def partner_request(rid: int, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    d = request_detail(db, r, full_phone=True)
    cols = [collector_stats(db, c) for c in db.scalars(select(Collector).where(Collector.partner_id == user.partner_id, Collector.active))]
    for c in cols:
        c["covers_zone"] = r.zone_id in (c["zone_id"], c["zone2_id"])
    cols.sort(key=lambda c: (not c["covers_zone"], -(c["behaviour"] or 0), c["upcoming"]))
    d["collector_options"] = cols
    return d


@app.post("/api/partner/requests/{rid}/deny")
def partner_deny(rid: int, body: ReasonIn, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    if r.status != "with_partner":
        raise HTTPException(400, "Only a request that is waiting for a collector can be denied.")
    S.deny(db, r, user, body.reason.strip() or "No reason given")
    db.commit()
    return {"ok": True}


class AssignIn(BaseModel):
    collector_id: int
    scheduled_at: str
    comment: str = ""


@app.post("/api/partner/requests/{rid}/assign")
def partner_assign(rid: int, body: AssignIn, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    if r.status not in ("with_partner", "assigned"):
        raise HTTPException(400, "This request can't be assigned now.")
    c = db.get(Collector, body.collector_id)
    if not c or c.partner_id != user.partner_id:
        raise HTTPException(400, "Choose one of your own collectors.")
    if not c.active:
        raise HTTPException(400, f"{c.name} is switched off. Choose another collector.")
    S.assign(db, r, c, datetime.fromisoformat(body.scheduled_at.replace("Z", "")), body.comment.strip(), user)
    db.commit()
    return request_detail(db, r, True)


class WeighIn(BaseModel):
    material_id: int
    kg: float


class CollectIn(BaseModel):
    items: list[WeighIn]


@app.post("/api/partner/requests/{rid}/collected")
def partner_collected(rid: int, body: CollectIn, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    if r.status != "assigned":
        raise HTTPException(400, "Only an assigned pickup can be marked collected.")
    S.mark_collected(db, r, checked_weights(db, body.items), "", user)
    db.commit()
    return request_detail(db, r, True)


@app.post("/api/partner/requests/{rid}/otp", summary="Send the household a new OTP")
def partner_new_otp(rid: int, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    new_otp_or_400(db, r, user)
    return request_detail(db, r, True)


@app.put("/api/partner/requests/{rid}/collected")
def partner_correct(rid: int, body: CorrectIn, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    apply_correction(db, r, body, user.name)
    return request_detail(db, r, True)


PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
PHOTO_MAX_BYTES = 10 * 1024 * 1024


@app.post("/api/partner/requests/{rid}/photo")
def partner_photo(rid: int, file: UploadFile = File(...), user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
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


@app.post("/api/partner/requests/{rid}/missed")
def partner_missed(rid: int, body: ReasonIn, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    r = my_request(db, rid, user)
    if r.status != "assigned":
        raise HTTPException(400, "Only an assigned pickup can be marked missed.")
    collector, when = r.collector, r.scheduled_at
    who = collector.name
    told = r.stage != "assigned"  # the household only knows about the visit once the collector acknowledged
    S.reset_visit(db, r)
    r.status, r.collector_id, r.scheduled_at = "with_partner", None, None
    db.add(Routing(request_id=r.id, partner_id=r.partner_id, routed_by=user.id, routed_at=S.now()))
    S.log(db, r, user.name, f"Visit by {who} missed: {body.reason}. Back to the agency to reassign", kind="Assignment")
    if told:
        msg = I.t(r.household.language, "missed_wa", code=r.code, when=I.when(r.household.language, when), reason=body.reason)
        S.notify(db, r, "whatsapp", "household", r.household.phone, msg, name=r.household.name or "Household")
        S.bot_say(db, r.household, msg, kind="template")
    S.notify(db, r, "whatsapp", "collector", collector.phone,
             f"PRIDE pickup {r.code} on {S.fmt_when(when) if when else ''} is off your list. Reason: {body.reason}",
             name=collector.name)
    S.push(db, S.collector_login(db, collector.id), f"Pickup {r.code} is off your list", body.reason, r)
    db.commit()
    return {"ok": True}


@app.get("/api/partner/collectors")
def my_collectors(user: User = Depends(partner_user), db: Session = Depends(get_db)):
    return [collector_stats(db, c) for c in db.scalars(select(Collector).where(Collector.partner_id == user.partner_id).order_by(Collector.name))]


class CollectorIn(BaseModel):
    name: str
    phone: str
    address: str
    zone_id: int
    zone2_id: int | None = None
    username: str = ""  # the collector's app sign-in; made from the name when left empty
    password: str = ""  # at least 6 characters; 123456 when left empty, to be changed in the app


def make_collector_login(db: Session, c: Collector, username: str = "", password: str = "") -> User:
    """Give a collector their app sign-in. They are reached in the app and on WhatsApp at their number."""
    import re
    taken = set(db.scalars(select(User.username)))
    username = username.strip().lower()
    if username:
        if not re.fullmatch(r"[a-z][a-z0-9._-]{2,39}", username):
            raise HTTPException(400, "User names are 3–40 letters or numbers, starting with a letter.")
        if username in taken:
            raise HTTPException(400, "That user name is taken. Choose another.")
    else:
        base = re.sub(r"[^a-z]", "", c.name.split()[0].lower()) or "collector"
        username, n = base, 1
        while username in taken or len(username) < 3:
            n += 1
            username = f"{base}{n}"
    if password and len(password) < 6:
        raise HTTPException(400, "Use at least 6 characters for the password.")
    u = User(username=username, password_hash=S.hash_password(password or "123456"), name=c.name, role="collector",
             collector_id=c.id, phone=c.phone, address=c.address, active=c.active)
    db.add(u)
    return u


@app.post("/api/partner/collectors")
def add_collector(body: CollectorIn, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    digits = "".join(ch for ch in body.phone if ch.isdigit())[-10:]
    if len(body.name.strip()) < 2 or len(digits) != 10 or digits[0] not in "6789":
        raise HTTPException(400, "Enter the full name and a valid 10-digit mobile number.")
    n = db.scalar(select(func.count()).select_from(Collector)) or 0
    c = Collector(code=f"WC-{n + 1:02d}", partner_id=user.partner_id,
                  name=body.name.strip(), phone=f"+91 {digits[:5]} {digits[5:]}", address=body.address.strip(),
                  zone_id=body.zone_id, zone2_id=body.zone2_id if body.zone2_id != body.zone_id else None,
                  joined_on=S.now().date())
    db.add(c)
    db.flush()
    S.fill_coordinates(db)
    u = make_collector_login(db, c, body.username, body.password)
    A.act(db, "Account", f"Added collector {c.name} with the app sign-in {u.username}")
    db.commit()
    return collector_stats(db, c)


class NewPasswordIn(BaseModel):
    password: str


@app.post("/api/partner/collectors/{cid}/password", summary="Set a new app password for one of my collectors")
def partner_reset_collector(cid: int, body: NewPasswordIn, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    c = db.get(Collector, cid)
    if not c or c.partner_id != user.partner_id:
        abort404()
    if len(body.password) < 6:
        raise HTTPException(400, "Use at least 6 characters.")
    from .auth import revoke_all
    u = S.collector_login(db, c.id) or make_collector_login(db, c)
    db.flush()
    u.password_hash = S.hash_password(body.password)
    revoke_all(db, u.id)
    A.act(db, "Account", f"Set a new app password for collector {c.name} ({u.username}); they are signed out")
    db.commit()
    return collector_stats(db, c)


@app.get("/api/partner/collectors/{cid}")
def my_collector(cid: int, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    c = db.get(Collector, cid)
    if not c or c.partner_id != user.partner_id:
        abort404()
    d = collector_stats(db, c)
    d["history"] = [request_out(r, True) for r in db.scalars(select(Request).where(Request.collector_id == c.id).order_by(Request.scheduled_at.desc()))]
    return d

# ---------------------------------------------------------------- phone simulators

@app.get("/api/wa/households")
def wa_households(db: Session = Depends(get_db)):
    return [{"code": h.code, "name": h.name or "New household", "phone": h.phone}
            for h in db.scalars(select(Household).order_by(Household.id))]


class PhoneIn(BaseModel):
    phone: str


@app.post("/api/wa/start")
def wa_start(body: PhoneIn, db: Session = Depends(get_db)):
    digits = "".join(ch for ch in body.phone if ch.isdigit())[-10:]
    if len(digits) != 10:
        raise HTTPException(400, "Enter a 10-digit mobile number.")
    phone = f"+91 {digits[:5]} {digits[5:]}"
    hh = db.scalar(select(Household).where(Household.phone == phone))
    if not hh:
        n = db.scalar(select(func.count()).select_from(Household)) or 0
        hh = Household(code=f"HH-{n + 1:04d}", phone=phone, created_at=S.now(), chat_state="start")
        db.add(hh)
        db.commit()
    return {"code": hh.code, "name": hh.name, "phone": hh.phone}


def wa_household(db: Session, phone: str) -> Household:
    hh = db.scalar(select(Household).where(Household.phone == phone))
    if not hh:
        raise HTTPException(404, "Unknown number. Start a chat first.")
    return hh


@app.get("/api/wa/messages")
def wa_messages(phone: str, after: int = 0, db: Session = Depends(get_db)):
    hh = wa_household(db, phone)
    rows = db.scalars(select(Message).where(Message.household_id == hh.id, Message.id > after).order_by(Message.id))
    return [{"id": m.id, "direction": m.direction, "body": m.body, "options": json.loads(m.options),
             "kind": m.kind, "media_url": m.media_url, "at": iso(m.created_at)} for m in rows]


def _require_simulator_access(authorization: str, db: Session):
    """Restrict simulator photo upload/preview in production to authenticated web admins."""
    prod = os.getenv("APP_ENV", "development").lower() == "production"
    enabled = os.getenv("WA_SIMULATOR_ENABLED", "1").lower() not in ("0", "false", "no")
    if prod or not enabled:
        user, _ = current_session(authorization, db)
        if user.role not in WEB_ROLES:
            raise HTTPException(403, "Simulator photo access is restricted in this environment.")


@app.post("/api/wa/photo")
def wa_photo(phone: str = Form(...), file: UploadFile = File(...),
             authorization: str = Header(default=""), db: Session = Depends(get_db)):
    _require_simulator_access(authorization, db)
    hh = wa_household(db, phone)
    data, ext, mime = M.validate_upload(file)
    saved = M.save_private_image("households", f"hh-{hh.id}", data, ext, mime)
    rp = RequestPhoto(request_id=None, household_id=hh.id, created_at=S.now(), **saved)
    db.add(rp)
    db.flush()
    media_url = f"/api/wa/photo/{rp.id}"
    bot.handle(db, hh, "", "photo", photo_id=rp.id, media_url=media_url)
    db.commit()
    return {"ok": True, "photo_id": rp.id, "media_url": media_url}


@app.get("/api/wa/photo/{pid}")
def wa_photo_get(pid: int, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    _require_simulator_access(authorization, db)
    rp = db.get(RequestPhoto, pid) or abort404()
    p = M.resolve_private_path(rp.path)
    if not p:
        raise HTTPException(404, "Photo not found.")
    return FileResponse(p, media_type=rp.mime, headers={"X-Content-Type-Options": "nosniff"})


class WaIn(BaseModel):
    phone: str
    text: str = ""
    kind: str = "text"


@app.post("/api/wa/send")
def wa_send(body: WaIn, db: Session = Depends(get_db)):
    hh = wa_household(db, body.phone)
    bot.handle(db, hh, body.text, body.kind)
    db.commit()
    return {"ok": True}


@app.get("/api/health")
def health():
    return {"ok": True, "time": iso(S.now())}

# ---------------------------------------------------------------- more endpoints, and grouping for the docs

from .masters import router as masters_router  # noqa: E402  (they use the helpers above)
from .reports import router as reports_router  # noqa: E402
from .webhooks import router as webhooks_router  # noqa: E402
from .routing import router as routing_router  # noqa: E402
from .collector_api import router as collector_router  # noqa: E402
from .location_api import router as location_router  # noqa: E402
from .ops import router as ops_router  # noqa: E402
from .zones_api import router as zones_router  # noqa: E402

for _r in (masters_router, reports_router, webhooks_router, routing_router, collector_router, ops_router, location_router, zones_router):
    app.include_router(_r)

# Groups for /api/docs and the endpoint catalogue, by path. First match wins.
TAGS = [
    ("/api/meta", "Reference data"),  # before /api/me, which it starts with
    ("/api/login", "Sign-in and profile"), ("/api/me", "Sign-in and profile"), ("/api/auth", "Sign-in and profile"),
    ("/api/partner/", "Agency app"), ("/api/requests", "Pickup requests"), ("/api/alerts", "Pickup requests"),
    ("/api/stats", "Dashboard"), ("/api/events", "Dashboard"),
    ("/api/partners", "Partners and collectors"), ("/api/collectors", "Partners and collectors"),
    ("/api/households", "Households"), ("/api/queries", "Households"), ("/api/faqs", "Households"),
    ("/api/questions", "Questionnaires"), ("/api/sets", "Questionnaires"), ("/api/personal", "Questionnaires"),
    ("/api/responses", "Questionnaires"), ("/api/festivals", "Questionnaires"), ("/api/campaigns", "Campaigns"),
    ("/api/documents", "Document library"), ("/api/routing", "Road routes and map"), ("/api/wa/", "WhatsApp simulator"),
    ("/api/meta", "Reference data"), ("/api/help", "Reference data"), ("/api/health", "Reference data"),
]
for _route in app.routes:
    if getattr(_route, "tags", None) == [] and getattr(_route, "path", "").startswith("/api"):
        _route.tags = [next((t for pre, t in TAGS if _route.path.startswith(pre)), "Other")]

# ---------------------------------------------------------------- serve the React build, when present

WEB = BASE_DIR.parent / "web" / "dist"
if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = (WEB / path).resolve()
        inside = f.is_relative_to(WEB.resolve())
        return FileResponse(f if path and inside and f.is_file() else WEB / "index.html")
