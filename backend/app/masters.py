"""Master data the central team keeps: zones, waste types and their monthly rates, partners,
collectors, sign-in accounts, help articles and household records. Partners can also edit their
own collectors. Every change is written to the audit trail (event table).
"""
import json
import re

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import media as M
from . import services as S
from .auth import ROLES, WEB_ROLES, admin, allowed, collector_user, current_user, partner_user, revoke_all, session_out, superadmin, user_out
from .db import get_db
from .main import UPLOADS, abort404, collector_stats, iso, partner_out
from .models import (
    Answer, AuthSession, Collector, HelpArticle, Household, LoginEvent, Material, Message, Partner, PersonaTrait,
    Query, QueryReply, Request, RequestPhoto, User, Zone, ZoneBoundaryVersion,
)

router = APIRouter(prefix="/api")
PARTNER_KINDS = ["DWCC", "Self-help group", "Waste-picker collective"]


def phone_or_400(raw: str, what: str = "mobile number") -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())[-10:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise HTTPException(400, f"Enter a valid 10-digit {what}.")
    return f"+91 {digits[:5]} {digits[5:]}"


def name_or_400(raw: str, what: str = "name", most: int = 80) -> str:
    v = raw.strip()
    if len(v) < 2:
        raise HTTPException(400, f"Enter the {what}.")
    if len(v) > most:
        raise HTTPException(400, f"Keep the {what} under {most} characters.")
    return v


def next_code(db: Session, col, prefix: str, width: int = 2) -> str:
    nums = [int(m.group(1)) for c in db.scalars(select(col)) if (m := re.search(r"(\d+)$", c or ""))]
    return f"{prefix}{(max(nums) if nums else 0) + 1:0{width}d}"


def audit(db: Session, user: User, text: str):
    S.log(db, None, user.name, text[:255], kind="Admin change" if user.role in WEB_ROLES else "Account")


def zones_or_400(db: Session, ids: list[int]) -> list[Zone]:
    zs = [db.get(Zone, i) for i in dict.fromkeys(ids)]
    if not zs or None in zs:
        raise HTTPException(400, "Choose at least one zone from the list.")
    return zs

# ---------------------------------------------------------------- zones

class ZoneIn(BaseModel):
    name: str
    code: str = ""
    lat: float
    lng: float


def zone_out(db: Session, z: Zone) -> dict:
    hh = db.scalar(select(func.count()).select_from(Household).where(Household.zone_id == z.id)) or 0
    req = db.scalar(select(func.count()).select_from(Request).where(Request.zone_id == z.id)) or 0
    pv = db.get(ZoneBoundaryVersion, z.published_version_id) if z.published_version_id else None
    draft = db.scalar(
        select(ZoneBoundaryVersion)
        .where(ZoneBoundaryVersion.zone_id == z.id, ZoneBoundaryVersion.status.in_(("draft", "approved")))
        .order_by(ZoneBoundaryVersion.version_no.desc())
    )
    return {
        "id": z.id, "no": z.no, "code": z.code, "name": z.name, "lat": z.lat, "lng": z.lng,
        "is_active": bool(z.is_active),
        "published_version_id": z.published_version_id,
        "published_version_no": pv.version_no if pv else None,
        "latest_draft_id": draft.id if draft else None,
        "latest_draft_status": draft.status if draft else None,
        "households": hh, "requests": req,
        "partners": [p.name for p in db.scalars(select(Partner)) if z in p.zones],
    }


def apply_zone(db: Session, z: Zone, body: ZoneIn):
    if not (12.6 <= body.lat <= 13.4 and 77.2 <= body.lng <= 78.0):  # Bengaluru and its edges
        raise HTTPException(400, "The map point must be in or near Bengaluru.")
    z.name = name_or_400(body.name, "zone name")
    others = select(Zone).where(Zone.id != (z.id or 0))
    if clash := db.scalar(others.where(Zone.name == z.name)):
        raise HTTPException(400, f"There's already a zone called {clash.name}.")
    code = body.code.strip().lower()[:16]
    if code and (clash := db.scalar(others.where(Zone.code == code))):
        raise HTTPException(400, f"Zone {clash.name} already uses the code {code}.")
    if not code:  # made from the name, numbered if taken
        base = re.sub(r"[^a-z]", "", z.name.lower())[:3] or "zone"
        code, n = base, 2
        while db.scalar(others.where(Zone.code == code)):
            code, n = f"{base}{n}", n + 1
    z.code, z.lat, z.lng = code, body.lat, body.lng


@router.get("/zones", tags=["Master data"], summary="Zones with households, requests and partners")
def zones(user: User = Depends(admin), db: Session = Depends(get_db)):
    return [zone_out(db, z) for z in db.scalars(select(Zone).order_by(Zone.no))]


@router.post("/zones", tags=["Master data"], summary="Add a new draft zone (Super Admin only)")
def add_zone(body: ZoneIn, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    z = Zone(no=(db.scalar(select(func.max(Zone.no))) or 0) + 1, is_active=False, published_version_id=None)
    apply_zone(db, z, body)
    db.add(z)
    audit(db, user, f"Created draft zone {z.name} ({z.code})")
    db.commit()
    return zone_out(db, z)


@router.put("/zones/{zid}", tags=["Master data"], summary="Update zone metadata (Super Admin only)")
def edit_zone(zid: int, body: ZoneIn, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    z = db.get(Zone, zid) or abort404()
    apply_zone(db, z, body)
    audit(db, user, f"Updated metadata for zone {z.name} ({z.code})")
    db.commit()
    return zone_out(db, z)

# ---------------------------------------------------------------- waste types and rates

class MaterialIn(BaseModel):
    name: str
    paid: bool = False
    rate_per_kg: float = 0


def material_out(m: Material) -> dict:
    return {"id": m.id, "code": m.code, "name": m.name, "paid": m.paid, "rate_per_kg": m.rate_per_kg}


def apply_material(db: Session, m: Material, body: MaterialIn, user: User):
    name = name_or_400(body.name, "waste type")
    if db.scalar(select(Material).where(Material.name == name, Material.id != (m.id or 0))):
        raise HTTPException(400, "There's already a waste type with that name.")
    rate = round(body.rate_per_kg, 2) if body.paid else 0
    if not 0 <= rate <= 1000:
        raise HTTPException(400, "The rate must be between ₹0 and ₹1,000 per kg.")
    if body.paid and rate == 0:
        raise HTTPException(400, "Set a rate above ₹0 for a paid waste type.")
    if m.id and (m.rate_per_kg or 0) != rate:
        audit(db, user, f"Rate for {name}: ₹{m.rate_per_kg:g} → ₹{rate:g} per kg")
    m.name, m.paid, m.rate_per_kg = name, body.paid, rate


@router.get("/materials", tags=["Master data"], summary="Waste types and their rates")
def materials(user: User = Depends(admin), db: Session = Depends(get_db)):
    return [material_out(m) for m in db.scalars(select(Material).order_by(Material.id))]


@router.post("/materials", tags=["Master data"], summary="Add a waste type")
def add_material(body: MaterialIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    m = Material(code="")
    apply_material(db, m, body, user)
    m.code = (re.sub(r"[^a-z]", "", m.name.lower())[:16] or "type") + str((db.scalar(select(func.max(Material.id))) or 0) + 1)
    db.add(m)
    audit(db, user, f"Added waste type {m.name}")
    db.commit()
    return material_out(m)


@router.put("/materials/{mid}", tags=["Master data"], summary="Rename a waste type or set this month's rate")
def edit_material(mid: int, body: MaterialIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    m = db.get(Material, mid) or abort404()
    apply_material(db, m, body, user)
    db.commit()
    return material_out(m)

# ---------------------------------------------------------------- partners

class PartnerIn(BaseModel):
    name: str
    kind: str
    phone: str
    address: str
    zone_ids: list[int]
    material_ids: list[int]
    active: bool = True


def apply_partner(db: Session, p: Partner, body: PartnerIn):
    p.name = name_or_400(body.name, "partner's name", 120)
    if body.kind not in PARTNER_KINDS:
        raise HTTPException(400, f"Choose the kind: {', '.join(PARTNER_KINDS)}.")
    if db.scalar(select(Partner).where(Partner.name == p.name, Partner.id != (p.id or 0))):
        raise HTTPException(400, "There's already a partner with that name.")
    mats = [db.get(Material, i) for i in dict.fromkeys(body.material_ids)]
    if not mats or None in mats:
        raise HTTPException(400, "Choose at least one waste type the partner takes.")
    p.kind, p.phone, p.address = body.kind, phone_or_400(body.phone, "phone number"), name_or_400(body.address, "address", 255)
    p.zones, p.materials, p.active = zones_or_400(db, body.zone_ids), mats, body.active


@router.post("/partners", tags=["Master data"], summary="Add a partner (DWCC, SHG or collective)")
def add_partner(body: PartnerIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    p = Partner(code=next_code(db, Partner.code, "PT-"))
    apply_partner(db, p, body)
    db.add(p)
    audit(db, user, f"Added partner {p.name}")
    db.commit()
    return partner_out(db, p)


@router.put("/partners/{pid}", tags=["Master data"], summary="Edit a partner's details, zones and waste types")
def edit_partner(pid: int, body: PartnerIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    p = db.get(Partner, pid) or abort404()
    if p.active and not body.active:
        busy = db.scalar(select(func.count()).select_from(Request).where(Request.partner_id == p.id, Request.status.in_(S.OPEN))) or 0
        if busy:
            raise HTTPException(400, f"{p.name} still has {busy} open request{'s' * (busy != 1)}. Send them to another partner first.")
        for u in db.scalars(select(User).where(User.partner_id == p.id)):
            revoke_all(db, u.id)
    apply_partner(db, p, body)
    audit(db, user, f"Edited partner {p.name}{'' if p.active else ' (switched off)'}")
    db.commit()
    return partner_out(db, p)

# ---------------------------------------------------------------- collectors

class CollectorEdit(BaseModel):
    name: str
    phone: str
    address: str
    zone_id: int
    zone2_id: int | None = None
    id_verified: bool = True
    kit_issued: bool = True
    active: bool = True


class CollectorNew(CollectorEdit):
    partner_id: int


def apply_collector(db: Session, c: Collector, body: CollectorEdit):
    c.name = name_or_400(body.name, "collector's name")
    phone = phone_or_400(body.phone)
    if db.scalar(select(Collector).where(Collector.phone == phone, Collector.id != (c.id or 0))):
        raise HTTPException(400, "Another collector already has that mobile number.")
    zones_or_400(db, [body.zone_id] + ([body.zone2_id] if body.zone2_id else []))
    if c.id and c.active and not body.active:
        upcoming = db.scalar(select(func.count()).select_from(Request).where(Request.collector_id == c.id, Request.status == "assigned")) or 0
        if upcoming:
            raise HTTPException(400, f"{c.name} has {upcoming} pickup{'s' * (upcoming != 1)} coming up. Assign them to someone else first.")
    c.phone, c.address = phone, name_or_400(body.address, "address", 255)
    c.zone_id, c.zone2_id = body.zone_id, body.zone2_id if body.zone2_id != body.zone_id else None
    c.id_verified, c.kit_issued, c.active = body.id_verified, body.kit_issued, body.active
    login = S.collector_login(db, c.id) if c.id else None
    if login:  # the collector's app sign-in follows the record: switched off together, same name and number
        if login.active and not c.active:
            revoke_all(db, login.id)
        login.active, login.name, login.phone, login.address = c.active, c.name, c.phone, c.address


@router.post("/collectors", tags=["Master data"], summary="Register a collector under a partner")
def admin_add_collector(body: CollectorNew, user: User = Depends(admin), db: Session = Depends(get_db)):
    p = db.get(Partner, body.partner_id)
    if not p or not p.active:
        raise HTTPException(400, "Choose an active partner.")
    c = Collector(code=next_code(db, Collector.code, "WC-"), partner_id=p.id, joined_on=S.now().date())
    apply_collector(db, c, body)
    db.add(c)
    db.flush()
    S.fill_coordinates(db)
    from .main import make_collector_login
    login = make_collector_login(db, c)
    audit(db, user, f"Registered collector {c.name} with {p.name}; app sign-in {login.username}")
    db.commit()
    return collector_stats(db, c)


@router.put("/collectors/{cid}", tags=["Master data"], summary="Edit a collector, or switch them off")
def admin_edit_collector(cid: int, body: CollectorEdit, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = db.get(Collector, cid) or abort404()
    apply_collector(db, c, body)
    audit(db, user, f"Edited collector {c.name}{'' if c.active else ' (switched off)'}")
    db.commit()
    return collector_stats(db, c)


@router.put("/partner/collectors/{cid}", tags=["Agency app"], summary="Edit one of my collectors, or switch them off")
def partner_edit_collector(cid: int, body: CollectorEdit, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    c = db.get(Collector, cid)
    if not c or c.partner_id != user.partner_id:
        abort404()
    apply_collector(db, c, body)
    audit(db, user, f"Edited collector {c.name}{'' if c.active else ' (switched off)'}")
    db.commit()
    return collector_stats(db, c)


def _save_collector_photo(db: Session, c: Collector, file: UploadFile, actor: User) -> dict:
    data, ext, mime = M.validate_upload(file)
    saved = M.save_private_image("collectors", f"col-{c.id}", data, ext, mime)
    old_path = c.photo
    c.photo = saved["path"]
    if old_path and old_path != c.photo:
        M.delete_private_file(old_path)
    audit(db, actor, f"Updated profile photo for collector {c.name}")
    db.commit()
    return collector_stats(db, c)


def _delete_collector_photo(db: Session, c: Collector, actor: User) -> dict:
    if c.photo:
        M.delete_private_file(c.photo)
        c.photo = ""
        audit(db, actor, f"Removed profile photo for collector {c.name}")
        db.commit()
    return {"ok": True}


def _serve_collector_photo(c: Collector):
    p = M.resolve_private_path(c.photo) if c.photo else None
    if not p:
        raise HTTPException(404, "Collector photo not found.")
    detected = M.detect_image_type(p.read_bytes())
    media_type = detected[1] if detected else "application/octet-stream"
    return FileResponse(p, media_type=media_type, headers={"X-Content-Type-Options": "nosniff"})


@router.post("/collectors/{cid}/photo", tags=["Master data"], summary="Upload or replace a collector's profile photo")
@router.put("/collectors/{cid}/photo", tags=["Master data"], summary="Replace a collector's profile photo")
def admin_upload_collector_photo(cid: int, file: UploadFile = File(...), user: User = Depends(admin), db: Session = Depends(get_db)):
    c = db.get(Collector, cid) or abort404()
    return _save_collector_photo(db, c, file, user)


@router.delete("/collectors/{cid}/photo", tags=["Master data"], summary="Remove a collector's profile photo")
def admin_delete_collector_photo(cid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = db.get(Collector, cid) or abort404()
    return _delete_collector_photo(db, c, user)


@router.get("/collectors/{cid}/photo", tags=["Master data"], summary="Fetch a collector's profile photo (authenticated)")
def get_collector_photo(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Collector, cid) or abort404()
    ok = (
        user.role == "superadmin"
        or (user.role == "power" and (allowed(db, user, "masters") or allowed(db, user, "requests")))
        or (user.role == "partner" and c.partner_id == user.partner_id)
        or (user.role == "collector" and c.id == user.collector_id)
    )
    if not ok:
        raise HTTPException(403, "You are not allowed to view this collector's photo.")
    return _serve_collector_photo(c)


@router.post("/partner/collectors/{cid}/photo", tags=["Agency app"], summary="Upload or replace one of my collectors' profile photo")
@router.put("/partner/collectors/{cid}/photo", tags=["Agency app"], summary="Replace one of my collectors' profile photo")
def partner_upload_collector_photo(cid: int, file: UploadFile = File(...), user: User = Depends(partner_user), db: Session = Depends(get_db)):
    c = db.get(Collector, cid)
    if not c or c.partner_id != user.partner_id:
        abort404()
    return _save_collector_photo(db, c, file, user)


@router.delete("/partner/collectors/{cid}/photo", tags=["Agency app"], summary="Remove one of my collectors' profile photo")
def partner_delete_collector_photo(cid: int, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    c = db.get(Collector, cid)
    if not c or c.partner_id != user.partner_id:
        abort404()
    return _delete_collector_photo(db, c, user)


@router.get("/partner/collectors/{cid}/photo", tags=["Agency app"], summary="Fetch one of my collectors' profile photo")
def partner_get_collector_photo(cid: int, user: User = Depends(partner_user), db: Session = Depends(get_db)):
    c = db.get(Collector, cid)
    if not c or c.partner_id != user.partner_id:
        abort404()
    return _serve_collector_photo(c)


@router.get("/collector/photo", tags=["Collector app"], summary="Fetch my own collector profile photo")
def collector_get_own_photo(user: User = Depends(collector_user), db: Session = Depends(get_db)):
    c = db.get(Collector, user.collector_id) or abort404()
    return _serve_collector_photo(c)

# ---------------------------------------------------------------- sign-in accounts

class UserEdit(BaseModel):
    name: str
    phone: str = ""
    address: str = ""
    language: str = "English"
    role: str  # superadmin | power | partner | collector
    partner_id: int | None = None  # for role partner (an agency's coordinator)
    collector_id: int | None = None  # for role collector
    active: bool = True


class UserNew(UserEdit):
    username: str
    password: str


def apply_user(db: Session, u: User, body: UserEdit, me: User):
    if body.role not in ROLES:
        raise HTTPException(400, "The role must be superadmin, power (power user), partner (agency) or collector.")
    if body.role == "partner":
        p = db.get(Partner, body.partner_id or 0)
        if not p or not p.active:
            raise HTTPException(400, "Choose the agency this person works for.")
    if body.role == "collector":
        c = db.get(Collector, body.collector_id or 0)
        if not c:
            raise HTTPException(400, "Choose the collector this sign-in is for.")
        other = S.collector_login(db, c.id)
        if other and other.id != u.id:
            raise HTTPException(400, f"{c.name} already has the sign-in {other.username}.")
    if u.id == me.id and (body.role != "superadmin" or not body.active):
        raise HTTPException(400, "You can't remove your own super admin access or switch yourself off.")
    if u.id and u.role == "superadmin" and (body.role != "superadmin" or not body.active):
        others = db.scalar(select(func.count()).select_from(User).where(User.role == "superadmin", User.active, User.id != u.id)) or 0
        if not others:
            raise HTTPException(400, "There must be at least one active super admin.")
    u.name = name_or_400(body.name)
    u.phone = phone_or_400(body.phone) if body.phone.strip() else ""
    u.address, u.language = body.address.strip()[:255], body.language
    u.role, u.partner_id = body.role, body.partner_id if body.role == "partner" else None
    u.collector_id = body.collector_id if body.role == "collector" else None
    if u.active and not body.active and u.id:
        revoke_all(db, u.id)
    u.active = body.active


@router.get("/users", tags=["Users and sign-ins"], summary="Everyone who can sign in")
def users(user: User = Depends(admin), db: Session = Depends(get_db)):
    out = []
    for u in db.scalars(select(User).order_by(User.role, User.name)):
        last = db.scalar(select(func.max(LoginEvent.at)).where(LoginEvent.user_id == u.id))
        out.append({**user_out(u), "last_sign_in": iso(last)})
    return out


@router.get("/users/{uid}", tags=["Users and sign-ins"], summary="A user with open sign-ins and recent sign-in places")
def get_user(uid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid) or abort404()
    open_ = db.scalars(select(AuthSession).where(AuthSession.user_id == u.id, AuthSession.revoked_at.is_(None),
                                                 AuthSession.expires_at > S.now()).order_by(AuthSession.id.desc()))
    logins = db.scalars(select(LoginEvent).where(LoginEvent.user_id == u.id).order_by(LoginEvent.id.desc()).limit(20))
    return {**user_out(u), "sessions": [session_out(s) for s in open_],
            "sign_ins": [{"at": iso(e.at), "lat": e.lat, "lng": e.lng, "device": e.device} for e in logins]}


@router.post("/users", tags=["Users and sign-ins"], summary="Add an account: super admin, power user, agency or collector")
def add_user(body: UserNew, user: User = Depends(admin), db: Session = Depends(get_db)):
    username = body.username.strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9._-]{2,39}", username):
        raise HTTPException(400, "User names are 3–40 letters or numbers, starting with a letter.")
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(400, "That user name is taken.")
    if len(body.password) < 6:
        raise HTTPException(400, "Use at least 6 characters for the password.")
    u = User(username=username, password_hash=S.hash_password(body.password))
    apply_user(db, u, body, user)
    db.add(u)
    audit(db, user, f"Added {ROLES[u.role].lower()} account {username}")
    db.commit()
    return user_out(u)


@router.put("/users/{uid}", tags=["Users and sign-ins"], summary="Edit an account, or switch it off (signs it out)")
def edit_user(uid: int, body: UserEdit, user: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid) or abort404()
    apply_user(db, u, body, user)
    audit(db, user, f"Edited account {u.username}{'' if u.active else ' (switched off)'}")
    db.commit()
    return user_out(u)


class ResetIn(BaseModel):
    password: str


@router.post("/users/{uid}/password", tags=["Users and sign-ins"], summary="Set a new password; signs the user out everywhere")
def reset_password(uid: int, body: ResetIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid) or abort404()
    if len(body.password) < 6:
        raise HTTPException(400, "Use at least 6 characters.")
    u.password_hash = S.hash_password(body.password)
    revoke_all(db, u.id)
    audit(db, user, f"Reset the password for {u.username}")
    db.commit()
    return {"ok": True}


@router.post("/users/{uid}/sign-out", tags=["Users and sign-ins"], summary="Sign a user out on every device")
def sign_out_user(uid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid) or abort404()
    revoke_all(db, u.id)
    audit(db, user, f"Signed {u.username} out everywhere")
    db.commit()
    return {"ok": True}

# ---------------------------------------------------------------- help articles (partner app)

class HelpIn(BaseModel):
    title: str
    points: list[str]


def apply_help(h: HelpArticle, body: HelpIn):
    h.title = name_or_400(body.title, "title", 120)
    pts = [p.strip() for p in body.points if p.strip()]
    if not pts or any(len(p) > 400 for p in pts):
        raise HTTPException(400, "Add at least one point, each under 400 characters.")
    h.points = json.dumps(pts, ensure_ascii=False)


def help_out(h: HelpArticle) -> dict:
    return {"id": h.id, "title": h.title, "points": json.loads(h.points)}


@router.post("/help", tags=["Master data"], summary="Add a help article to the partner app")
def add_help(body: HelpIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = HelpArticle()
    apply_help(h, body)
    db.add(h)
    audit(db, user, f"Added help article {h.title}")
    db.commit()
    return help_out(h)


@router.put("/help/{hid}", tags=["Master data"], summary="Edit a help article")
def edit_help(hid: int, body: HelpIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = db.get(HelpArticle, hid) or abort404()
    apply_help(h, body)
    audit(db, user, f"Edited help article {h.title}")
    db.commit()
    return help_out(h)


@router.delete("/help/{hid}", tags=["Master data"], summary="Remove a help article")
def delete_help(hid: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = db.get(HelpArticle, hid) or abort404()
    audit(db, user, f"Removed help article {h.title}")
    db.delete(h)
    db.commit()
    return {"ok": True}

# ---------------------------------------------------------------- households

class HouseholdIn(BaseModel):
    name: str = ""
    address: str = ""
    zone_id: int | None = None
    language: str = "English"
    age_band: str = ""
    gender: str = ""
    dwelling: str = ""
    questions_opted_out: bool = False


@router.put("/households/{hid}", tags=["Households"], summary="Correct a household's profile or stop questions")
def edit_household(hid: int, body: HouseholdIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    from . import bot, i18n as I
    h = db.get(Household, hid) or abort404()
    if body.language not in I.LANGS:
        raise HTTPException(400, f"Choose a language: {', '.join(I.LANGS)}.")
    if body.age_band and body.age_band not in bot.AGES:
        raise HTTPException(400, "Choose an age band from the list.")
    if body.zone_id and not db.get(Zone, body.zone_id):
        raise HTTPException(400, "Choose a zone from the list.")
    h.name, h.address = body.name.strip()[:80], body.address.strip()[:255]
    h.zone_id, h.language, h.age_band = body.zone_id, body.language, body.age_band
    h.gender, h.dwelling, h.questions_opted_out = body.gender[:24], body.dwelling[:24], body.questions_opted_out
    audit(db, user, f"Edited household {h.code}")
    db.commit()
    return {"ok": True, "id": h.id, "code": h.code}


@router.get("/households/{hid}/messages", tags=["Households"], summary="A household's WhatsApp conversation")
def household_messages(hid: int, limit: int = 200, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = db.get(Household, hid) or abort404()
    rows = list(db.scalars(select(Message).where(Message.household_id == h.id).order_by(Message.id.desc()).limit(min(limit, 1000))))
    # The central team sees the conversation with any OTP hidden; the code is for the household only.
    return [{"id": m.id, "direction": m.direction, "body": hide_otp(m.body) if m.kind == "otp" else m.body, "kind": m.kind,
             "at": iso(m.created_at)} for m in reversed(rows)]


def hide_otp(body: str) -> str:
    return re.sub(r"(?<![-\d])\d{4,6}(?!\d)", "••••", body)


class EraseIn(BaseModel):
    confirm: str  # the household code, typed again


@router.post("/households/{hid}/erase", tags=["Households"], summary="Erase a household's personal data (DPDP request)")
def erase_household(hid: int, body: EraseIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Removes the name, phone, address, chat, answers and persona. Pickup and weight records stay,
    without the address, so totals and partner payments still add up."""
    h = db.get(Household, hid) or abort404()
    if body.confirm.strip().upper() != h.code:
        raise HTTPException(400, f"Type the household code {h.code} to confirm.")
    open_ = db.scalar(select(func.count()).select_from(Request).where(Request.household_id == h.id, Request.status.in_(S.OPEN))) or 0
    if open_:
        raise HTTPException(400, "This household has a pickup in progress. Cancel or finish it first.")
    for model in (Message, Answer, PersonaTrait):
        for row in db.scalars(select(model).where(model.household_id == h.id)):
            db.delete(row)
    for q in db.scalars(select(Query).where(Query.household_id == h.id)):
        q.text = "(erased)"
        for r in db.scalars(select(QueryReply).where(QueryReply.query_id == q.id)):
            r.body = "(erased)"
    for rp in db.scalars(select(RequestPhoto).where(RequestPhoto.household_id == h.id)):
        M.delete_private_file(rp.path)
        db.delete(rp)
    for r in db.scalars(select(Request).where(Request.household_id == h.id)):
        if r.pickup_photo:
            (UPLOADS / r.pickup_photo.rsplit("/", 1)[-1]).unlink(missing_ok=True)
        r.address, r.note, r.pickup_photo, r.has_photo = "(erased)", "", "", False
    h.name, h.address, h.phone = "", "", f"erased-{h.code}"
    h.age_band = h.gender = h.dwelling = ""
    h.questions_opted_out, h.chat_state, h.chat_data = True, "start", "{}"
    audit(db, user, f"Erased the personal data of household {h.code}")
    db.commit()
    return {"ok": True}
