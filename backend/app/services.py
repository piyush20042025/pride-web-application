"""Business rules shared by the API, the WhatsApp bot and the seed script."""
import hashlib
import json
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import math
import secrets

from . import activity as A
from . import i18n as I
from .models import (
    Alert, Answer, Assignment, Campaign, Collector, Event, Festival, Household, Message, Notification,
    PersonaTrait, PickupItem, Query, QueryReply, Question, QuestionSet, Rating, Request, Routing, Send, SetQuestion,
    Setting, Trip, TripPoint, User,
)

EDIT_DAYS = 7  # collected weights can be corrected for this long

SLA_HOURS = 72
OPEN = ("new", "with_partner", "assigned")
STAGES = ("assigned", "acknowledged", "on_the_way", "arrived")  # where the collector is, while status is "assigned"
STEPS = ("new", "with_partner", *STAGES, "collected", "rated")
STEP_LABEL = {"new": "With the central team", "with_partner": "With the agency",
              "assigned": "Assigned, waiting for the collector", "acknowledged": "Acknowledged", "on_the_way": "On the way",
              "arrived": "At the door", "collected": "Collected", "rated": "Rated", "cancelled": "Cancelled"}

# Settings the super admin can change in the MIS, with their defaults and allowed range.
SETTINGS = {
    "otp_digits": (4, 4, 6, "Digits in the household's OTP"),
    "otp_tries": (5, 3, 10, "Wrong OTP tries before the OTP is locked"),
    "ack_minutes": (30, 5, 720, "Minutes a collector has to acknowledge before the agency is alerted"),
    "track_seconds": (15, 5, 120, "Seconds between location points during a trip"),
    "stalled_minutes": (20, 5, 240, "Minutes without movement on the way before an alert"),
    "far_metres": (500, 100, 5000, "Metres from the household beyond which a collection is flagged"),
    "trail_days": (30, 1, 365, "Days a trip's location trail is kept"),
}


def setting(db: Session, name: str) -> int:
    row = db.get(Setting, name)
    try:
        return int(row.value) if row else SETTINGS[name][0]
    except ValueError:
        return SETTINGS[name][0]


def step(req: Request) -> str:
    """The request's step in the full flow: new, with_partner, assigned, acknowledged, on_the_way, arrived, collected, rated."""
    return (req.stage or "assigned") if req.status == "assigned" else req.status


def metres(lat1, lng1, lat2, lng2) -> float:
    """Straight-line distance between two points."""
    if None in (lat1, lng1, lat2, lng2):
        return 0.0
    r, p1, p2 = 6371000, math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def hash_password(pw: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), b"pride-prototype", 100_000).hex()


def season_of(d: date) -> str:
    """Seasons as used by the India Meteorological Department."""
    m = d.month
    if m in (1, 2):
        return "Winter"
    if m in (3, 4, 5):
        return "Summer"
    if m in (6, 7, 8, 9):
        return "Monsoon"
    return "Post-monsoon"


def fmt_when(dt: datetime | None) -> str:
    if not dt:
        return ""

    day = dt.strftime("%a")
    month = dt.strftime("%b")
    time = dt.strftime("%I:%M %p").lstrip("0")

    return f"{day} {dt.day} {month}, {time}"


def mask_phone(p: str) -> str:
    digits = "".join(ch for ch in p if ch.isdigit())[-10:]
    return f"{digits[:5]} ••{digits[-3:]}" if len(digits) == 10 else p

# ---------------------------------------------------------------- timeline & messages

def log(db: Session, request: Request | None, actor: str, text: str, at: datetime | None = None,
        kind: str | None = None, who: str = "user"):
    """Add a line to the request's timeline. With `kind`, the same line goes in the activity log."""
    db.add(Event(request_id=request.id if request else None, actor=actor, text=text[:255], at=at or now()))
    if kind:
        code = f"{request.code}: " if request else ""
        A.act(db, kind, code + text, request, who=who, name=actor, at=at)


WHO = {"household": "household", "collector": "waste collector", "partner": "agency"}


def notify(db: Session, request: Request | None, channel: str, recipient_type: str, recipient: str, body: str,
           at: datetime | None = None, name: str = "", *, status: str = "delivered",
           wa_message_id: str = "", kind: str = ""):
    """Record a WhatsApp message the platform sends. Nothing is ever sent by SMS."""
    db.add(Notification(request_id=request.id if request else None, channel=channel, recipient_type=recipient_type,
                        recipient=recipient, body=body, status=status, created_at=at or now(),
                        wa_message_id=wa_message_id, kind=kind))
    if channel == "whatsapp":
        short = body if len(body) <= 110 else body[:110] + "…"
        to = f"{name} ({WHO.get(recipient_type, recipient_type)}, {mask_phone(recipient)})" if name \
            else f"{WHO.get(recipient_type, recipient_type)} {mask_phone(recipient)}"
        A.act(db, "WhatsApp sent", f"To {to}: {short}".replace("\n", " "), request, who="platform", at=at)


def push(db: Session, users, title: str, body: str, request: Request | None = None, at: datetime | None = None):
    """An in-app notification to one user or several. The app shows it as a phone notification."""
    for u in ([users] if isinstance(users, User) else list(users or [])):
        db.add(Notification(request_id=request.id if request else None, channel="app", recipient_type=u.role,
                            recipient=u.username, user_id=u.id, title=title[:120], body=body, status="delivered",
                            created_at=at or now()))
        A.act(db, "Notification sent", f"App notification to {u.name} ({WHO.get(u.role, u.role)}): {title}", request,
              who="platform", at=at)


def partner_users(db: Session, partner_id: int | None) -> list[User]:
    if not partner_id:
        return []
    return list(db.scalars(select(User).where(User.partner_id == partner_id, User.role == "partner", User.active)))


def collector_login(db: Session, collector_id: int | None) -> User | None:
    if not collector_id:
        return None
    return db.scalar(select(User).where(User.collector_id == collector_id, User.role == "collector"))


def alert(db: Session, kind: str, request: Request | None, message: str, partner_id: int | None = None) -> bool:
    """Raise an alert for the central team, once per kind and request while it is open."""
    rid = request.id if request else None
    if rid and db.scalar(select(Alert).where(Alert.kind == kind, Alert.request_id == rid)):
        old = db.scalar(select(Alert).where(Alert.kind == kind, Alert.request_id == rid))
        if old.acknowledged_at is None:
            return False
        old.message, old.created_at, old.acknowledged_at = message[:255], now(), None  # raised again
    else:
        db.add(Alert(kind=kind, request_id=rid, partner_id=partner_id or (request.partner_id if request else None),
                     message=message[:255], created_at=now()))
    A.act(db, "Alert", f"Alert raised for the central team: {message}", request, who="platform")
    return True


def bot_say(db: Session, hh: Household, body: str, options: list[str] | None = None, kind: str = "text",
            at: datetime | None = None, list_button: str | None = None, flow: dict | None = None,
            media_url: str = "", wa_message_id: str = "", send_gateway: bool = True):
    db.add(Message(household_id=hh.id, direction="out", body=body, options=json.dumps(options or []),
                   kind=kind, media_url=media_url, wa_message_id=wa_message_id, created_at=at or now()))
    if at is None and send_gateway:
        from . import wa_gateway
        wa_gateway.push(hh.phone, body, options, list_button, flow)
# ---------------------------------------------------------------- request lifecycle

def next_code(db: Session, model, prefix: str, start: int) -> str:
    max_n = start - 1
    for code in db.scalars(select(model.code)):
        if code and code.startswith(prefix):
            suffix = code[len(prefix):]
            if suffix.isdigit():
                max_n = max(max_n, int(suffix))
    return f"{prefix}{max_n + 1}"


def route_to_partner(db: Session, req: Request, partner_id: int, user) -> Routing:
    r = Routing(request_id=req.id, partner_id=partner_id, routed_by=user.id, routed_at=now())
    db.add(r)
    req.partner_id = partner_id
    req.status = "with_partner"
    req.routed_at = now()
    db.flush()
    log(db, req, user.name, f"Sent to agency {r.partner.name}", kind="Assignment")
    types = ", ".join(i.material.name for i in req.items)
    notify(db, req, "whatsapp", "partner", r.partner.phone,
           f"PRIDE: new pickup {req.code} from {req.zone.name} ({types}, about {req.est_kg:g} kg). "
           "Open the app to assign a collector.", name=r.partner.name)
    push(db, partner_users(db, partner_id), f"New request {req.code}",
         f"{req.household.name or 'Household'}, {req.zone.name} · {types}", req)
    return r


def open_routing(db: Session, req: Request) -> Routing | None:
    return db.scalar(select(Routing).where(Routing.request_id == req.id, Routing.response == "pending")
                     .order_by(Routing.id.desc()))


def deny(db: Session, req: Request, user, reason: str):
    r = open_routing(db, req)
    if r:
        r.response, r.reason, r.responded_at = "denied", reason, now()
    partner_name = req.partner.name if req.partner else "Agency"
    req.status, req.partner_id, req.collector_id, req.scheduled_at = "new", None, None, None
    log(db, req, user.name, f"Denied by {partner_name}: {reason}", kind="Assignment")
    alert(db, "denied", req, f"{partner_name} denied {req.code}: {reason}", r.partner_id if r else None)


def reset_visit(db: Session, req: Request):
    """Clear the collector's progress and OTP, and close any open trip, when a pickup changes hands."""
    for t in db.scalars(select(Trip).where(Trip.request_id == req.id, Trip.ended_at.is_(None))):
        t.ended_at = now()
    req.stage, req.acknowledged_at, req.started_at, req.arrived_at = "assigned", None, None, None
    req.otp_hash, req.otp_sent_at, req.otp_tries, req.otp_locked, req.otp_ok_at = "", None, 0, False, None


def assign(db: Session, req: Request, collector: Collector, when: datetime, comment: str, user):
    r = open_routing(db, req)
    if r:
        r.response, r.responded_at = "accepted", now()
    previous = db.get(Collector, req.collector_id) if req.collector_id and req.collector_id != collector.id else None
    first = req.collector_id is None
    db.add(Assignment(request_id=req.id, collector_id=collector.id, assigned_by=user.id, scheduled_at=when,
                      comment=comment, created_at=now()))
    reset_visit(db, req)
    req.collector_id, req.scheduled_at, req.status, req.assigned_at = collector.id, when, "assigned", now()
    db.flush()
    hh = req.household
    items = ", ".join(i.material.name for i in req.items)
    log(db, req, user.name, f"{'Assigned' if first else 'Reassigned'} to {collector.name} for {fmt_when(when)}",
        kind="Assignment")
    if previous:
        push(db, collector_login(db, previous.id), f"Pickup {req.code} moved",
             "Your agency gave this pickup to someone else.", req)
    # The collector is told in the app and on WhatsApp. The household hears once the collector acknowledges.
    wa = (f"PRIDE: {collector.partner.name} assigned you pickup {req.code} in {req.zone.name}, {fmt_when(when)}. "
          f"{items}, about {req.est_kg:g} kg. Open the app and tap \"I'll collect this\".")
    if comment:
        wa += f" Note: {comment}"
    notify(db, req, "whatsapp", "collector", collector.phone, wa, name=collector.name)
    push(db, collector_login(db, collector.id), f"New pickup {req.code}",
         f"{(hh.name or 'Household').split()[0]}, {req.zone.name} · {fmt_when(when)}", req)
    log(db, req, "Platform", "App notification and WhatsApp sent to the collector")

# ---------------------------------------------------------------- the collector's visit

def new_otp_code(db: Session) -> str:
    n = setting(db, "otp_digits")
    return "".join(secrets.choice("0123456789") for _ in range(n)) if n else ""


def hash_otp(req: Request, code: str) -> str:
    return hashlib.sha256(f"pride-otp:{req.id}:{code.strip()}".encode()).hexdigest()


def send_otp(db: Session, req: Request, key: str = "ack_wa") -> str:
    """Make a new OTP, keep its hash, and send the code to the household on WhatsApp."""
    code = new_otp_code(db)
    req.otp_hash, req.otp_sent_at, req.otp_tries, req.otp_locked, req.otp_ok_at = hash_otp(req, code), now(), 0, False, None
    hh, c = req.household, req.collector
    def text(otp):
        return I.t(hh.language, key, code=req.code, when=I.when(hh.language, req.scheduled_at), collector=c.name,
                   ccode=c.code, partner=c.partner.name, otp=otp, first=c.name.split()[0])
    # The code itself is only in the household's WhatsApp chat. Logs and the MIS get the message with it hidden.
    notify(db, req, "whatsapp", "household", hh.phone, text("••••"), name=hh.name or "Household")
    bot_say(db, hh, text(code), kind="otp")
    return code


def send_collector_photo(db: Session, req: Request):
    """Send the assigned collector's profile photo to the household on WhatsApp (never blocks OTP/acknowledge)."""
    from . import media as M
    from . import wa_gateway

    c, hh = req.collector, req.household
    if not c or not c.photo:
        return
    # Prevent duplicate collector photo notifications for the same request
    already = db.scalar(select(Notification).where(
        Notification.request_id == req.id,
        Notification.kind == "collector_photo",
        Notification.status.in_(("sent", "delivered")),
    ))
    if already:
        return
    p = M.resolve_private_path(c.photo)
    if not p:
        return
    try:
        data = p.read_bytes()
        detected = M.detect_image_type(data)
        if not detected:
            return
        _, mime = detected
        caption = I.t(hh.language, "collector_photo_caption", collector=c.name, ccode=c.code,
                      partner=c.partner.name, when=I.when(hh.language, req.scheduled_at))
        res = wa_gateway.send_meta_image(hh.phone, data, mime, p.name, caption)
        status = res["status"]  # "sent" | "failed" | "skipped"
        notify(db, req, "whatsapp", "household", hh.phone, f"[Collector photo] {caption}",
               name=hh.name or "Household", status=status, wa_message_id=res.get("wa_message_id", ""),
               kind="collector_photo")
        bot_say(db, hh, caption, kind="image", media_url=f"/api/collectors/{c.id}/photo",
                wa_message_id=res.get("wa_message_id", ""), send_gateway=False)
    except Exception:
        # Never break collector acknowledgement or OTP delivery if photo sending fails
        notify(db, req, "whatsapp", "household", hh.phone, "[Collector photo] Delivery failed",
               name=hh.name or "Household", status="failed", kind="collector_photo")


def acknowledge(db: Session, req: Request, user):
    """The collector says "I'll collect this". The household gets the collector's photo, name and the OTP."""
    req.stage, req.acknowledged_at = "acknowledged", now()
    send_collector_photo(db, req)
    send_otp(db, req)
    log(db, req, user.name, f"{user.name} acknowledged; OTP sent to the household on WhatsApp", kind="Pickup")
    push(db, partner_users(db, req.partner_id), f"{user.name} acknowledged {req.code}", "The household has the OTP.", req)
    for a in db.scalars(select(Alert).where(Alert.request_id == req.id, Alert.kind == "no_ack", Alert.acknowledged_at.is_(None))):
        a.acknowledged_at = now()


def decline(db: Session, req: Request, user, reason: str):
    """The collector can't go. The pickup returns to the agency to give to someone else."""
    reset_visit(db, req)
    req.status, req.collector_id, req.scheduled_at = "with_partner", None, None
    db.add(Routing(request_id=req.id, partner_id=req.partner_id, routed_by=user.id, routed_at=now()))
    log(db, req, user.name, f"{user.name} can't go: {reason}. Back to the agency to reassign", kind="Pickup")
    push(db, partner_users(db, req.partner_id), f"{user.name} can't take {req.code}", f"{reason}. Assign someone else.", req)
    if req.partner:
        notify(db, req, "whatsapp", "partner", req.partner.phone,
               f"PRIDE: {user.name} can't take pickup {req.code} ({reason}). Please assign someone else in the app.",
               name=req.partner.name)


def start_journey(db: Session, req: Request, user, lat, lng, mode: str, planned_m, planned_s) -> Trip:
    for t in db.scalars(select(Trip).where(Trip.request_id == req.id, Trip.ended_at.is_(None))):
        t.ended_at = now()
    at = now()
    trip = Trip(request_id=req.id, collector_id=req.collector_id, mode=mode if mode in ("scooter", "foot") else "scooter",
                started_at=at, start_lat=lat, start_lng=lng, planned_m=planned_m, planned_s=planned_s,
                last_lat=lat, last_lng=lng, last_at=at if lat is not None else None)
    db.add(trip)
    db.flush()
    if lat is not None and lng is not None:
        db.add(TripPoint(trip_id=trip.id, at=at, lat=lat, lng=lng))
    req.stage, req.started_at = "on_the_way", at
    km = f" ({planned_m / 1000:.1f} km)" if planned_m else ""
    log(db, req, user.name, f"Journey started{km}", kind="Pickup")
    hh = req.household
    eta = max(1, round((planned_s or 0) / 60)) if planned_s else None
    body = I.t(hh.language, "onway_wa" if eta else "onway_wa_noeta", collector=req.collector.name, eta=eta or "", code=req.code)
    notify(db, req, "whatsapp", "household", hh.phone, body, name=hh.name or "Household")
    bot_say(db, hh, body, kind="template")
    return trip


def open_trip(db: Session, req: Request) -> Trip | None:
    return db.scalar(select(Trip).where(Trip.request_id == req.id, Trip.ended_at.is_(None)).order_by(Trip.id.desc()))


def add_points(db: Session, trip: Trip, points: list[tuple[float, float, float | None, datetime | None]]) -> int:
    """Store location points sent by the collector's phone during a trip."""
    n = 0
    for lat, lng, accuracy, at in points:
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            continue
        at = at or now()
        if trip.last_lat is not None:
            step_m = metres(trip.last_lat, trip.last_lng, lat, lng)
            if step_m < 3:  # standing still: only note that the phone is still reporting
                trip.last_at = at
                continue
            trip.travelled_m = (trip.travelled_m or 0) + round(step_m)
        db.add(TripPoint(trip_id=trip.id, at=at, lat=lat, lng=lng, accuracy=accuracy))
        trip.last_lat, trip.last_lng, trip.last_at = lat, lng, at
        n += 1
    return n


def arrived(db: Session, req: Request, user, lat=None, lng=None):
    at = now()
    trip = open_trip(db, req)
    if trip:
        trip.arrived_at = at
        if lat is not None and lng is not None:
            add_points(db, trip, [(lat, lng, None, at)])
    req.stage, req.arrived_at = "arrived", at
    log(db, req, user.name, "Arrived at the household", kind="Pickup")


def check_otp(db: Session, req: Request, code: str, user) -> dict:
    """Check the code the household gave. Wrong tries are counted; too many lock the OTP."""
    limit = setting(db, "otp_tries")
    if req.otp_locked:
        return {"ok": False, "locked": True, "left": 0}
    if req.otp_hash and secrets.compare_digest(req.otp_hash, hash_otp(req, code)):
        req.otp_ok_at = now()
        log(db, req, user.name, "OTP checked", kind="OTP")
        return {"ok": True}
    req.otp_tries = (req.otp_tries or 0) + 1
    log(db, req, user.name, f"Wrong OTP entered ({req.otp_tries} of {limit})", kind="OTP")
    if req.otp_tries >= limit:
        req.otp_locked = True
        alert(db, "otp", req, f"{req.code}: OTP locked after {req.otp_tries} wrong tries by {user.name}. Send a new OTP.")
        push(db, partner_users(db, req.partner_id), f"OTP locked on {req.code}",
             f"{user.name} entered {req.otp_tries} wrong OTPs. Send a new OTP from the pickup.", req)
        return {"ok": False, "locked": True, "left": 0}
    if req.otp_tries == 3:
        alert(db, "otp", req, f"{req.code}: 3 wrong OTPs entered by {user.name}")
    return {"ok": False, "locked": False, "left": limit - req.otp_tries}


def resend_otp(db: Session, req: Request, actor: str, who: str = "user"):
    send_otp(db, req, "newotp_wa")
    log(db, req, actor, "New OTP sent to the household on WhatsApp", kind="OTP", who=who)
    for a in db.scalars(select(Alert).where(Alert.request_id == req.id, Alert.kind == "otp", Alert.acknowledged_at.is_(None))):
        a.acknowledged_at = now()


def mark_collected(db: Session, req: Request, items: list[tuple[int, float]], photo: str, user,
                   lat: float | None = None, lng: float | None = None):
    """Record what was collected. Normally the collector does this at the door, after the OTP;
    the agency can do it for a collector whose phone isn't working."""
    by_collector = getattr(user, "role", "") == "collector"
    req.weighed.clear()
    for material_id, kg in items:
        if kg > 0:
            req.weighed.append(PickupItem(material_id=material_id, kg=kg))
    req.total_kg = round(sum(kg for _, kg in items), 1)
    at = now()
    req.collected_at, req.status = at, "collected"
    req.recorded_by, req.collected_lat, req.collected_lng = ("collector" if by_collector else "partner"), lat, lng
    for t in db.scalars(select(Trip).where(Trip.request_id == req.id, Trip.ended_at.is_(None))):
        t.ended_at = at
        if lat is not None and lng is not None:
            add_points(db, t, [(lat, lng, None, at)])
    if photo:
        req.pickup_photo = photo
    db.flush()
    db.refresh(req)
    how = "" if by_collector else " (recorded by the agency, without the household's OTP)"
    log(db, req, user.name, f"Collected: {weights_text(req)}{how}", kind="Collection")
    hh = req.household
    if by_collector:
        push(db, partner_users(db, req.partner_id), f"{user.name} collected {req.code}",
             f"{req.total_kg:g} kg · {', '.join(w.material.name for w in req.weighed)}", req)
        far = metres(lat, lng, req.lat, req.lng)
        if far > setting(db, "far_metres"):
            alert(db, "far", req, f"{req.code}: collection recorded {far / 1000:.1f} km from the household's location")
    body = I.t(hh.language, "collected_wa", kg=f"{req.total_kg:g}", code=req.code, collector=req.collector.name)
    notify(db, req, "whatsapp", "household", hh.phone, body, name=hh.name or "Household")
    bot_say(db, hh, body, I.opts(hh.language, "rating"), kind="template")
    hh.chat_state = "rate_punctuality"
    hh.chat_data = json.dumps({"request_id": req.id})


def weights_text(req: Request) -> str:
    return ", ".join(f"{w.material.name if w.material else w.material_id} {w.kg:g} kg" for w in req.weighed) + f" (total {req.total_kg:g} kg)"


def can_correct(req: Request, at: datetime | None = None) -> bool:
    return req.status in ("collected", "rated") and req.collected_at is not None \
        and (at or now()) - req.collected_at <= timedelta(days=EDIT_DAYS)


def correct_collected(db: Session, req: Request, items: list[tuple[int, float]], who: str):
    """Change the weights recorded after a pickup, within a week. The household is not messaged again."""
    before = weights_text(req)
    req.weighed.clear()
    db.flush()
    for material_id, kg in items:
        if kg > 0:
            req.weighed.append(PickupItem(material_id=material_id, kg=kg))
    req.total_kg = round(sum(kg for _, kg in items if kg > 0), 1)
    db.flush()
    db.refresh(req)
    log(db, req, who, f"Corrected collected weights: {before} \u2192 {weights_text(req)}", kind="Collection")


def save_rating(db: Session, req: Request, punctuality: int | None = None, behaviour: int | None = None):
    r = req.rating or Rating(request_id=req.id, collector_id=req.collector_id, created_at=now())
    if punctuality is not None:
        r.punctuality = punctuality
    if behaviour is not None:
        r.behaviour = behaviour
        req.status = "rated"
        log(db, req, req.household.name or "Household", f"Rated punctuality {r.punctuality}, behaviour {behaviour}",
            kind="Request", who="household")
        if min(r.punctuality or 5, behaviour) <= 2:
            alert(db, "low_rating", req, f"Low rating for {req.collector.name} on {req.code}")
    db.add(r)


def late(req: Request, at: datetime | None = None) -> bool:
    """Collected after 72 hours, or still open past 72 hours."""
    end = req.collected_at or (at or now()) if req.status != "cancelled" else req.created_at
    return (end - req.created_at) > timedelta(hours=SLA_HOURS)


def refresh_late_alerts(db: Session):
    at = now()
    cutoff = at - timedelta(hours=SLA_HOURS)
    for req in db.scalars(select(Request).where(Request.status.in_(OPEN), Request.created_at < cutoff)):
        if not db.scalar(select(Alert).where(Alert.kind == "late", Alert.request_id == req.id)):
            db.add(Alert(kind="late", request_id=req.id, partner_id=req.partner_id,
                         message=f"{req.code} is past the 72-hour limit", created_at=at))
    # A collector who hasn't acknowledged in time: the agency is told, and the collector reminded on WhatsApp.
    # Only pickups assigned since the collector app came in (they have an app notification) are checked.
    wait = at - timedelta(minutes=setting(db, "ack_minutes"))
    for req in db.scalars(select(Request).where(Request.status == "assigned", Request.stage == "assigned",
                                                Request.assigned_at < wait)):
        told = db.scalar(select(Notification).where(Notification.request_id == req.id, Notification.channel == "app",
                                                    Notification.recipient_type == "collector",
                                                    Notification.created_at >= req.assigned_at))
        if not told or db.scalar(select(Alert).where(Alert.kind == "no_ack", Alert.request_id == req.id)):
            continue
        c = req.collector
        mins = setting(db, "ack_minutes")
        alert(db, "no_ack", req, f"{req.code}: {c.name} has not acknowledged in {mins} minutes")
        push(db, partner_users(db, req.partner_id), f"{c.name} hasn't acknowledged {req.code}",
             "Call them, or assign the pickup to someone else.", req)
        notify(db, req, "whatsapp", "collector", c.phone,
               f"PRIDE reminder: pickup {req.code} in {req.zone.name} is waiting for you. "
               "Open the app and tap \"I'll collect this\".", name=c.name)
    # Location trails are kept only for the agreed number of days after a trip ends.
    old = at - timedelta(days=setting(db, "trail_days"))
    stale = [t.id for t in db.scalars(select(Trip).where(Trip.ended_at.is_not(None), Trip.ended_at < old))]
    if stale:
        for p in db.scalars(select(TripPoint).where(TripPoint.trip_id.in_(stale))):
            db.delete(p)
    # On the way but the phone has stopped reporting, or hasn't moved, for a long time.
    still = at - timedelta(minutes=setting(db, "stalled_minutes"))
    for trip in db.scalars(select(Trip).where(Trip.ended_at.is_(None), Trip.arrived_at.is_(None))):
        req = db.get(Request, trip.request_id)
        last_move = db.scalar(select(func.max(TripPoint.at)).where(TripPoint.trip_id == trip.id)) or trip.started_at
        if req and req.status == "assigned" and req.stage == "on_the_way" and last_move < still:
            alert(db, "stalled", req, f"{req.code}: {trip.collector.name} is on the way but has not moved since {last_move.strftime('%I:%M %p').lstrip('0')}")
    from . import media as M
    M.cleanup_staged_photos(db, at)
    db.commit()

# ---------------------------------------------------------------- questionnaires and personas

def festival_on(db: Session, d: date) -> Festival | None:
    return db.scalar(select(Festival).where(Festival.starts_on <= d, Festival.ends_on >= d))


def eligible(db: Session, qs: QuestionSet, hh: Household, at: datetime) -> tuple[bool, str]:
    """Whether this set may go to this household now, and if not, why."""
    why_not = may_ask(hh)
    if why_not:
        return False, why_not
    if qs.gender != "Any" and hh.gender != qs.gender:
        return False, "gender does not match"
    bands = [b.strip() for b in qs.age_bands.split(",")] if qs.age_bands != "Any" else []
    if bands and hh.age_band not in bands:
        return False, "age band does not match"
    if qs.season != "Any" and season_of(at.date()) != qs.season:
        return False, "not this season"
    if qs.festival_id and not (qs.festival.starts_on <= at.date() <= qs.festival.ends_on):
        return False, "festival not on"
    if qs.needs_question_id:
        a = db.scalar(select(Answer).where(Answer.household_id == hh.id, Answer.question_id == qs.needs_question_id)
                      .order_by(Answer.id.desc()))
        if not a or a.answer != qs.needs_answer:
            return False, "earlier answer does not match"
    if db.scalar(select(Send).where(Send.set_id == qs.id, Send.household_id == hh.id)):
        return False, "already sent"
    last = db.scalar(select(func.max(Send.sent_at)).where(Send.household_id == hh.id))
    if last and at - last < timedelta(days=qs.gap_days):
        return False, f"last set was under {qs.gap_days} days ago"
    return True, ""


def may_ask(hh: Household) -> str:
    """Empty if this household may be sent questions; otherwise the reason it may not."""
    if not hh.consent_questions_at or hh.questions_opted_out:
        return "has not agreed to questions"
    if hh.age_band == "Under 18" and not hh.guardian_consent_at:
        return "under 18 without a parent's consent"
    return ""


def send_set(db: Session, qs: QuestionSet, at: datetime | None = None) -> dict:
    at = at or now()
    sent, skipped = [], {}
    for hh in db.scalars(select(Household).order_by(Household.id)):
        ok, why = eligible(db, qs, hh, at)
        if ok:
            s = Send(set_id=qs.id, household_id=hh.id, sent_at=at, status="queued")
            db.add(s)
            db.flush()
            sent.append(hh.code)
            if hh.chat_state in ("menu", "start", "done"):
                start_questions(db, hh, s)
        else:
            skipped[why] = skipped.get(why, 0) + 1
    db.commit()
    return {"sent": len(sent), "households": sent, "skipped": skipped}


def start_questions(db: Session, hh: Household, s: Send):
    s.status = "asking"
    n = len(s.question_set.questions)
    bot_say(db, hh, I.t(hh.language, "q_intro", name=(" " + hh.name.split()[0]) if hh.name else "", n=n), kind="template")
    hh.chat_state = "questions"
    hh.chat_data = json.dumps({"send_id": s.id})
    ask_current(db, hh, s)


def question_in(q: Question, lang: str | None) -> tuple[str, list[str]]:
    """The question and its choices in the household's language, falling back to English."""
    english = json.loads(q.options)
    tr = json.loads(q.translations or "{}").get(I.lang_of(lang)) or {}
    shown = tr.get("options") or []
    return tr.get("text") or q.text, shown if len(shown) == len(english) else english


def ask_current(db: Session, hh: Household, s: Send):
    sq = s.question_set.questions[s.position]
    text, shown = question_in(sq.question, hh.language)
    bot_say(db, hh, f"Q{s.position + 1}. {text}", shown + I.opts(hh.language, "skip"))


def record_answer(db: Session, hh: Household, s: Send, text: str) -> bool:
    """Store the answer to the current question, always in English. Returns True when the set is finished."""
    sq = s.question_set.questions[s.position]
    english = json.loads(sq.question.options) + ["Skip"]
    _, shown = question_in(sq.question, hh.language)
    choice = I.choose(text, (english, shown + I.opts(hh.language, "skip")), hh.language)
    if choice is None:
        bot_say(db, hh, I.t(hh.language, "tap_choice"), shown + I.opts(hh.language, "skip"))
        return False
    if choice != "Skip":
        db.add(Answer(send_id=s.id, household_id=hh.id, question_id=sq.question_id, answer=choice, answered_at=now()))
        if sq.question.trait:
            set_trait(db, hh, sq.question.trait, choice, s.question_set.name)
    s.position += 1
    if s.position >= len(s.question_set.questions):
        s.status = "completed"
        return True
    ask_current(db, hh, s)
    return False


def set_trait(db: Session, hh: Household, trait: str, value: str, source: str):
    t = db.scalar(select(PersonaTrait).where(PersonaTrait.household_id == hh.id, PersonaTrait.trait == trait))
    if not t:
        t = PersonaTrait(household_id=hh.id, trait=trait)
        db.add(t)
    t.value, t.source, t.updated_at = value, source, now()


def pick_option(text: str, options: list[str]) -> str | None:
    t = text.strip()
    if t.isdigit() and 1 <= int(t) <= len(options):
        return options[int(t) - 1]
    for o in options:
        if o.lower() == t.lower():
            return o
    return None


def persona(db: Session, hh: Household) -> list[dict]:
    """Profile facts, facts from requests, and traits from answers, each with its source."""
    out = []
    if hh.age_band:
        out.append({"trait": "Age band", "value": hh.age_band, "source": "Profile"})
    if hh.gender:
        out.append({"trait": "Gender", "value": hh.gender, "source": "Profile"})
    out.append({"trait": "Language", "value": hh.language, "source": "Chats"})
    reqs = list(db.scalars(select(Request).where(Request.household_id == hh.id)))
    if hh.zone:
        out.append({"trait": "Area", "value": f"{hh.dwelling or 'Home'}, {hh.zone.name}".strip(", "), "source": "Requests"})
    if reqs:
        kinds: dict[str, int] = {}
        for r in reqs:
            for i in r.items:
                kinds[i.material.name] = kinds.get(i.material.name, 0) + 1
        top = sorted(kinds, key=kinds.get, reverse=True)[:2]
        out.append({"trait": "Usually gives", "value": ", ".join(top), "source": f"{len(reqs)} requests"})
        months = sorted({r.created_at.strftime("%b") for r in reqs})
        out.append({"trait": "Active months", "value": ", ".join(months), "source": "Requests"})
    for t in db.scalars(select(PersonaTrait).where(PersonaTrait.household_id == hh.id).order_by(PersonaTrait.updated_at)):
        out.append({"trait": t.trait, "value": t.value, "source": t.source})
    return out


# ---------------------------------------------------------------- personalised question sets

def readable(q: Question, hh: Household) -> bool:
    """True if the question exists in the household's language (English, or a full translation)."""
    lang = I.lang_of(hh.language)
    if lang == "English":
        return True
    tr = json.loads(q.translations or "{}").get(lang) or {}
    return bool(tr.get("text")) and len(tr.get("options") or []) == len(json.loads(q.options))


def question_fit(q: Question, hh: Household, at: datetime) -> list[str] | None:
    """Why this question suits this household now (e.g. ["Diwali", "Woman"]), or None if it doesn't."""
    if not readable(q, hh):
        return None
    why = []
    if q.gender != "Any":
        if hh.gender != q.gender:
            return None
        why.append(q.gender)
    if q.age_bands != "Any":
        if hh.age_band not in [b.strip() for b in q.age_bands.split(",")]:
            return None
        why.append(f"Age {hh.age_band}")
    if q.season != "Any":
        if season_of(at.date()) != q.season:
            return None
        why.append(q.season)
    if q.festival_id:
        if not (q.festival.starts_on <= at.date() <= q.festival.ends_on):
            return None
        why.append(q.festival.name)
    return why or ["Everyone"]


def personal_pick(db: Session, hh: Household, at: datetime, gap_days: int, max_q: int):
    """Choose questions for one household from its persona. Returns (picks, reason_if_none)."""
    why_not = may_ask(hh)
    if why_not:
        return [], why_not
    last = db.scalar(select(func.max(Send.sent_at)).where(Send.household_id == hh.id))
    if last and at - last < timedelta(days=gap_days):
        return [], f"last set was under {gap_days} days ago"
    if db.scalar(select(Send).where(Send.household_id == hh.id, Send.status.in_(("queued", "asking")))):
        return [], "still answering an earlier set"
    answered = set(db.scalars(select(Answer.question_id).where(Answer.household_id == hh.id)))
    asked = set(db.scalars(select(SetQuestion.question_id).join(Send, Send.set_id == SetQuestion.set_id)
                           .where(Send.household_id == hh.id)))
    buckets = {"festival": [], "persona": [], "season": [], "general": []}
    for q in db.scalars(select(Question).where(Question.active).order_by(Question.id)):
        if q.id in answered or q.id in asked:
            continue
        why = question_fit(q, hh, at)
        if why is not None:
            kind = ("festival" if q.festival_id else "season" if q.season != "Any"
                    else "persona" if why != ["Everyone"] else "general")
            buckets[kind].append((q, why))
    # One festival question, one that fits the person's age or gender, one for the season;
    # then fill up with more about the person, then general ones.
    picks = []
    for kind in ("festival", "persona", "season", "persona", "general", "general", "festival", "season"):
        if len(picks) < max_q and buckets[kind]:
            picks.append(buckets[kind].pop(0))
    if not picks:
        return [], "no new questions fit this person"
    return picks, ""


def send_personal(db: Session, households: list[Household], gap_days: int, max_q: int, at: datetime | None = None) -> dict:
    at = at or now()
    sent, skipped = [], {}
    for hh in households:
        picks, why = personal_pick(db, hh, at, gap_days, max_q)
        if not picks:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        qs = QuestionSet(name=f"For {hh.name or hh.code}, {at.day} {at:%b %Y}", kind="personal", household_id=hh.id,
                         status="active", gap_days=gap_days, created_at=at)
        qs.questions = [SetQuestion(question_id=q.id, position=i) for i, (q, _) in enumerate(picks)]
        db.add(qs)
        db.flush()
        s = Send(set_id=qs.id, household_id=hh.id, sent_at=at, status="queued")
        db.add(s)
        db.flush()
        if hh.chat_state in ("menu", "start", "done"):
            start_questions(db, hh, s)
        sent.append(hh.code)
    db.commit()
    return {"sent": len(sent), "households": sent, "skipped": skipped}

# ---------------------------------------------------------------- questions from households

TOPICS = [  # checked in this order; the first match wins
    ("Clothes", ("cloth", "saree", "shirt", "textile", "fabric")),
    ("E-waste", ("e-waste", "ewaste", "battery", "phone", "laptop", "appliance", "charger")),
    ("Payment", ("pay", "price", "rate", "money", "rupee", "cash", "how much", "get for", "charge")),
    ("Pickup", ("pickup", "pick up", "come", "time", "slot", "late", "sunday", "weekend", "morning", "evening",
                "didn't come", "missed")),
    ("Collector", ("collector", "waste picker", "behaviour", "rude", "id card")),
    ("Recycling", ("recycle", "where does", "happen", "landfill")),
    ("Societies", ("apartment", "association", "rwa", "society", "community")),
]


def guess_topic(text: str) -> str:
    low = text.lower()
    for topic, words in TOPICS:
        if any(w in low for w in words):
            return topic
    return "General"


def create_query(db: Session, hh: Household, text: str, at: datetime | None = None) -> Query:
    n = db.scalar(select(func.count()).select_from(Query)) or 0
    q = Query(code=f"Q-{1001 + n}", household_id=hh.id, text=text.strip(), topic=guess_topic(text),
              status="open", created_at=at or now())
    db.add(q)
    db.flush()
    return q


def reply_query(db: Session, q: Query, author: str, text: str, close: bool) -> Query:
    at = now()
    q.replies.append(QueryReply(author=author, body=text.strip(), created_at=at))
    q.status, q.answered_at = ("closed" if close else "answered"), q.answered_at or at
    if close:
        q.closed_at = at
    lang = q.household.language
    body = I.t(lang, "query_reply", code=q.code, text=text.strip()) + "\n\n" + I.t(lang, "type0")
    notify(db, None, "whatsapp", "household", q.household.phone, body)
    bot_say(db, q.household, body, kind="template")
    return q


# ---------------------------------------------------------------- campaigns

def campaign_fit(q: Question, hh: Household, camp: Campaign) -> list[str] | None:
    """Why this question suits this person in this campaign, or None if it doesn't."""
    if not readable(q, hh):
        return None
    if q.festival_id and q.festival_id != camp.festival_id:
        return None
    if q.season != "Any" and q.season != camp.season:
        return None
    why = []
    if q.festival_id:
        why.append(q.festival.name)
    if q.season != "Any":
        why.append(q.season)
    if q.gender != "Any":
        if hh.gender != q.gender:
            return None
        why.append(q.gender)
    if q.age_bands != "Any":
        if hh.age_band not in [b.strip() for b in q.age_bands.split(",")]:
            return None
        why.append(f"Age {hh.age_band}")
    return why


def campaign_pick(db: Session, camp: Campaign, hh: Household, at: datetime):
    """Order questions for one person: about them and the event first, then the event, then them, then general.
    Within each group, take one question per theme in turn so a sequence covers different themes."""
    why_not = may_ask(hh)
    if why_not:
        return [], why_not
    last = db.scalar(select(func.max(Send.sent_at)).where(Send.household_id == hh.id))
    if last and at - last < timedelta(days=camp.gap_days):
        return [], f"last set was under {camp.gap_days} days ago"
    seen = set(db.scalars(select(Answer.question_id).where(Answer.household_id == hh.id)))
    seen |= set(db.scalars(select(SetQuestion.question_id).join(Send, Send.set_id == SetQuestion.set_id)
                           .where(Send.household_id == hh.id)))
    groups: dict[int, dict[str, list]] = {0: {}, 1: {}, 2: {}, 3: {}}
    for q in db.scalars(select(Question).where(Question.active).order_by(Question.id)):
        if q.id in seen:
            continue
        why = campaign_fit(q, hh, camp)
        if why is None:
            continue
        event = bool(q.festival_id) or q.season != "Any"
        person = q.gender != "Any" or q.age_bands != "Any"
        g = 0 if event and person else 1 if event else 2 if person else 3
        groups[g].setdefault(q.section or "General", []).append((q, why or ["Everyone"]))
    picks = []
    for g in range(4):
        sections = groups[g]
        while sections and len(picks) < camp.max_questions:
            for sec in list(sections):
                if len(picks) >= camp.max_questions:
                    break
                picks.append(sections[sec].pop(0))
                if not sections[sec]:
                    del sections[sec]
    return (picks, "") if picks else ([], "no new questions fit this person")


def plan_campaign(db: Session, camp: Campaign, at: datetime | None = None) -> dict:
    """Build (or rebuild) each household's own question set for the campaign. Nothing is sent yet."""
    at = at or now()
    for old in db.scalars(select(QuestionSet).where(QuestionSet.campaign_id == camp.id)):
        if not db.scalar(select(Send).where(Send.set_id == old.id)):
            db.delete(old)
    db.flush()
    planned, skipped = 0, {}
    for hh in db.scalars(select(Household).order_by(Household.id)):
        picks, why = campaign_pick(db, camp, hh, at)
        if not picks:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        qs = QuestionSet(name=camp.name, kind="campaign", campaign_id=camp.id, household_id=hh.id, status="draft",
                         gap_days=camp.gap_days, season=camp.season, festival_id=camp.festival_id, created_at=at)
        qs.questions = [SetQuestion(question_id=q.id, position=i, why=", ".join(w)) for i, (q, w) in enumerate(picks)]
        db.add(qs)
        planned += 1
    camp.status = "planned"
    db.commit()
    return {"planned": planned, "skipped": skipped}


def launch_campaign(db: Session, camp: Campaign, at: datetime | None = None) -> dict:
    """Send every planned set. Each person answers their questions in order on WhatsApp."""
    at = at or now()
    sent = 0
    for qs in db.scalars(select(QuestionSet).where(QuestionSet.campaign_id == camp.id)):
        if not qs.questions or db.scalar(select(Send).where(Send.set_id == qs.id)):
            continue
        hh = db.get(Household, qs.household_id)
        qs.status = "active"
        s = Send(set_id=qs.id, household_id=hh.id, sent_at=at, status="queued")
        db.add(s)
        db.flush()
        if hh.chat_state in ("menu", "start", "done"):
            start_questions(db, hh, s)
        sent += 1
    camp.status, camp.launched_at = "launched", at
    db.commit()
    return {"sent": sent}


def fill_coordinates(db) -> int:
    """Gives a map position to every partner, collector, household and request that has none.

    Real positions will come from the household's WhatsApp location pin and from the
    partner's records. Until then each one is placed near the centre of its zone, at a
    spot that depends only on its id, so it stays put between runs. Returns how many were set.
    """
    import math
    from sqlalchemy import select
    from .models import Collector, Household, Partner, Request, Zone

    zones = {z.id: z for z in db.scalars(select(Zone))}

    def near(zone_id, seed, km):
        z = zones.get(zone_id)
        if not z:
            return None, None
        a = (seed * 2654435761 % 3600) / 10          # an angle, 0 to 360
        r = km * (0.25 + (seed * 40503 % 1000) / 1333)  # 25% to 100% of the distance
        return (round(z.lat + r * math.cos(math.radians(a)) / 111.0, 6),
                round(z.lng + r * math.sin(math.radians(a)) / 108.5, 6))

    n = 0
    for p in db.scalars(select(Partner).where(Partner.lat.is_(None))):
        if p.zones:
            p.lat, p.lng = near(p.zones[0].id, 7000 + p.id, 0.5)
            n += 1
    for c in db.scalars(select(Collector).where(Collector.lat.is_(None))):
        c.lat, c.lng = near(c.zone_id, 3000 + c.id, 0.9)
        n += 1
    for h in db.scalars(select(Household).where(Household.lat.is_(None))):
        if h.zone_id:
            h.lat, h.lng = near(h.zone_id, h.id, 1.3)
            n += 1
    db.flush()
    for r in db.scalars(select(Request).where(Request.lat.is_(None))):
        h = db.get(Household, r.household_id)
        if h and h.zone_id == r.zone_id and h.lat is not None:
            r.lat, r.lng = h.lat, h.lng
        else:
            r.lat, r.lng = near(r.zone_id, 9000 + r.id, 1.3)
        n += 1
    return n