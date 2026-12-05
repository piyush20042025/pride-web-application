"""Sign-in with JWT, shared by the web MIS and the mobile app, and the four roles and their permissions.

Signing in gives two tokens:
  access token   sent as "Authorization: Bearer <token>" on every call; short-lived
  refresh token  used only on /api/auth/refresh to get a new access token
Both carry the sign-in's jti. The sign-in is a row in auth_session, so signing out,
a password reset or switching a user off cancels the tokens at once.

Settings (environment or backend/.env):
  JWT_SECRET            signing key; if unset, one is made and kept in backend/.jwt_secret
  JWT_ACCESS_MINUTES    access token life, default 480 (one working day)
  JWT_REFRESH_DAYS      how long a sign-in lasts without a password, default 7
"""
import os
import secrets
import time
import uuid
from datetime import timedelta

import jwt
from fastapi import APIRouter, Depends, File, Header, HTTPException, Request as HttpRequest, UploadFile
from pydantic import BaseModel
from sqlalchemy import or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from . import activity as A
from . import services as S
from .db import BASE_DIR, get_db
from .models import AuthSession, LoginEvent, RolePermission, User

# ---------------------------------------------------------------- roles and permissions
# Four kinds of user. Super admins and power users use the web MIS; agencies and collectors use the mobile app.
ROLES = {"superadmin": "Super admin", "power": "Power user", "partner": "Agency (partner)", "collector": "Waste collector"}
WEB_ROLES = ("superadmin", "power")
APP_ROLES = ("partner", "collector")
# MIS modules. A power user's level in each is none | view | edit, set by the super admin.
MODULES = [
    ("dashboard", "Dashboard"), ("map", "Live map"), ("requests", "Requests"), ("alerts", "Alerts"),
    ("households", "Households"), ("questions", "Questions & campaigns"), ("responses", "Responses & analytics"),
    ("reports", "Reports"), ("whatsapp", "WhatsApp messages"), ("documents", "Documents"),
    ("masters", "Masters"), ("users", "Users"), ("roles", "Roles & permissions"), ("settings", "Settings"),
    ("activity", "Activity log"),
]
POWER_DEFAULT = {
    "dashboard": "view", "map": "view", "requests": "edit", "alerts": "edit", "households": "edit", "questions": "edit",
    "responses": "view", "reports": "view", "whatsapp": "view", "documents": "none", "masters": "none", "users": "none",
    "roles": "none", "settings": "none", "activity": "none",
}
SUPER_ONLY = ("activity", "roles", "users")  # never open to power users, whatever the table says
# Which module an MIS endpoint belongs to, by path. First match wins.
PATH_MODULE = [
    ("/api/stats", "dashboard"), ("/api/events", "dashboard"), ("/api/live", "map"),
    ("/api/requests", "requests"), ("/api/alerts", "alerts"),
    ("/api/households", "households"), ("/api/queries", "households"), ("/api/faqs", "households"),
    ("/api/questions", "questions"), ("/api/sets", "questions"), ("/api/personal", "questions"),
    ("/api/festivals", "questions"), ("/api/campaigns", "questions"),
    ("/api/responses", "responses"), ("/api/reports", "reports"), ("/api/exports", "reports"),
    ("/api/notifications", "whatsapp"), ("/api/documents", "documents"),
    ("/api/zones", "masters"), ("/api/materials", "masters"), ("/api/partners", "masters"),
    ("/api/collectors", "masters"), ("/api/help", "masters"),
    ("/api/users", "users"), ("/api/roles", "roles"), ("/api/settings", "settings"),
    ("/api/activity", "activity"), ("/api/audit", "activity"),
]
# Agencies, collectors, zones and waste types are reference data: any web user may read them.
OPEN_READS = ("/api/partners", "/api/collectors", "/api/zones", "/api/materials")


def permissions(db: Session, role: str) -> dict:
    """The level a role has in every module."""
    if role == "superadmin":
        return {m: "edit" for m, _ in MODULES}
    if role != "power":
        return {}
    saved = {p.module: p.level for p in db.scalars(select(RolePermission).where(RolePermission.role == role))}
    out = {m: saved.get(m, POWER_DEFAULT[m]) for m, _ in MODULES}
    for m in SUPER_ONLY:
        out[m] = "none"
    return out


def allowed(db: Session, user: User, module: str, level: str = "view") -> bool:
    have = permissions(db, user.role).get(module, "none")
    return have == "edit" or (level == "view" and have == "view")

ALGO = "HS256"
ACCESS_MINUTES = int(os.getenv("JWT_ACCESS_MINUTES", "480"))
REFRESH_DAYS = int(os.getenv("JWT_REFRESH_DAYS", "7"))


def _secret() -> str:
    if os.getenv("JWT_SECRET"):
        return os.environ["JWT_SECRET"]
    f = BASE_DIR / ".jwt_secret"
    if not f.is_file():
        f.write_text(secrets.token_urlsafe(48))
        f.chmod(0o600)
    return f.read_text().strip()


SECRET = _secret()
router = APIRouter(prefix="/api", tags=["Sign-in and profile"])
EXPIRED = "Your sign-in has expired. Please sign in again."


def _token(user: User, sess: AuthSession, typ: str, exp: int) -> str:
    now = int(time.time())
    claims = {"sub": str(user.id), "sid": sess.jti, "typ": typ, "iat": now, "exp": exp}
    if typ == "access":
        claims["role"] = user.role
    return jwt.encode(claims, SECRET, algorithm=ALGO)


def issue(db: Session, user: User, client: str, device: str) -> dict:
    """Start a sign-in and return its tokens."""
    at = S.now()
    sess = AuthSession(jti=uuid.uuid4().hex, user_id=user.id, client=client, issued_at=at,
                       expires_at=at + timedelta(days=REFRESH_DAYS), device=device[:40])
    db.add(sess)
    db.flush()
    return tokens(user, sess)


def tokens(user: User, sess: AuthSession) -> dict:
    now = int(time.time())
    access = _token(user, sess, "access", now + ACCESS_MINUTES * 60)
    refresh_left = int((sess.expires_at - S.now()).total_seconds())
    return {"token": access,  # kept for partner app v2.1, which reads "token"
            "access_token": access, "refresh_token": _token(user, sess, "refresh", now + max(refresh_left, 1)),
            "token_type": "bearer", "expires_in": ACCESS_MINUTES * 60}


def _decode(token: str, typ: str) -> dict:
    try:
        claims = jwt.decode(token, SECRET, algorithms=[ALGO], options={"require": ["exp", "sub", "sid"]})
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, EXPIRED)
    except jwt.PyJWTError:
        raise HTTPException(401, "Please sign in again.")
    if claims.get("typ") != typ:
        raise HTTPException(401, "Please sign in again.")
    return claims


def _live_session(db: Session, claims: dict) -> tuple[User, AuthSession]:
    sess = db.scalar(select(AuthSession).where(AuthSession.jti == claims["sid"]))
    user = db.get(User, int(claims["sub"])) if sess else None
    if not sess or not user or sess.user_id != user.id or sess.revoked_at or sess.expires_at <= S.now() or not can_sign_in(user):
        raise HTTPException(401, EXPIRED)
    A.set_user(user, sess.client)
    at = S.now()
    if not user.last_seen_at or (at - user.last_seen_at).total_seconds() > 60:
        # One statement that only writes if nobody else just did, so requests arriving together can't clash.
        # "Last seen" is never worth failing a request for.
        stale = at - timedelta(seconds=60)
        try:
            db.execute(update(User).where(User.id == user.id, or_(User.last_seen_at.is_(None), User.last_seen_at < stale))
                       .values(last_seen_at=at).execution_options(synchronize_session=False))
            db.commit()
            set_committed_value(user, "last_seen_at", at)
        except SQLAlchemyError:
            db.rollback()
    return user, sess


def can_sign_in(user: User) -> bool:
    """Switched-off users can't sign in; nor can the people of a switched-off agency, or a switched-off collector."""
    if not user.active:
        return False
    if user.role == "partner":
        return bool(user.partner and user.partner.active)
    if user.role == "collector":
        c = user.collector
        return bool(c and c.active and c.partner and c.partner.active)
    return user.role in WEB_ROLES


def bearer(authorization: str) -> str:
    return authorization.removeprefix("Bearer ").strip()


def current_session(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> tuple[User, AuthSession]:
    token = bearer(authorization)
    if not token:
        raise HTTPException(401, "Please sign in.")
    return _live_session(db, _decode(token, "access"))


def current_user(s: tuple[User, AuthSession] = Depends(current_session)) -> User:
    return s[0]


def admin(request: HttpRequest, user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
    """A web MIS user who may make this call. The module comes from the path; reading needs
    "view" and changing needs "edit". The super admin may do everything."""
    if user.role not in WEB_ROLES:
        raise HTTPException(403, "Only the central team can do this.")
    if user.role == "superadmin":
        return user
    path, reading = request.url.path, request.method in ("GET", "HEAD")
    if "/api/" in path:
        path = path[path.index("/api/"):]
    module = next((m for pre, m in PATH_MODULE if path.startswith(pre)), None)
    if module is None or (reading and path.startswith(OPEN_READS)):
        return user
    if not allowed(db, user, module, "view" if reading else "edit"):
        label = dict(MODULES)[module]
        raise HTTPException(403, f"Your role can't {'open' if reading else 'change'} {label}. Ask the super admin.")
    return user


def superadmin(user: User = Depends(current_user)) -> User:
    if user.role != "superadmin":
        raise HTTPException(403, "Only the super admin can do this.")
    return user


def partner_user(user: User = Depends(current_user)) -> User:
    if user.role != "partner":
        raise HTTPException(403, "Only agencies can do this.")
    return user


def collector_user(user: User = Depends(current_user)) -> User:
    if user.role != "collector" or not user.collector_id:
        raise HTTPException(403, "Only waste collectors can do this.")
    return user


def revoke_all(db: Session, user_id: int, keep: str | None = None):
    """Sign a user out everywhere (except the sign-in `keep`)."""
    for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))):
        if s.jti != keep:
            s.revoked_at = S.now()


def user_out(u: User, db: Session | None = None) -> dict:
    """A user. With `db`, a web user's permissions are included (the MIS builds its menu from them)."""
    c = u.collector
    partner = u.partner or (c.partner if c else None)
    out = {"id": u.id, "username": u.username, "name": u.name, "role": u.role, "role_name": ROLES.get(u.role, u.role),
           "phone": u.phone, "address": u.address, "language": u.language, "active": u.active, "photo": u.photo,
           "last_seen_at": u.last_seen_at.isoformat() if u.last_seen_at else None,
           "partner": {"id": partner.id, "code": partner.code, "name": partner.name} if partner else None,
           "collector": {"id": c.id, "code": c.code, "name": c.name, "lat": c.lat, "lng": c.lng} if c else None}
    if db is not None and u.role in WEB_ROLES:
        out["permissions"] = permissions(db, u.role)
    return out

# ---------------------------------------------------------------- endpoints

class LoginIn(BaseModel):
    username: str
    password: str
    lat: float | None = None
    lng: float | None = None
    device: str = ""
    client: str = ""  # mis | app; worked out from device when empty


@router.post("/login", summary="Sign in; returns access and refresh tokens")
def login(body: LoginIn, db: Session = Depends(get_db)):
    tried = body.username.strip().lower()
    user = db.scalar(select(User).where(User.username == tried))
    # Which app is asking. Older clients don't say, so it is worked out from the device or the account.
    client = body.client if body.client in ("mis", "app") else (
        "mis" if "web" in body.device.lower() or (user is not None and user.role in WEB_ROLES) else "app")
    app_name = A.APP_OF[client]

    def fail(status: int, message: str, why: str):
        A.act(db, "Sign-in failed", why, who="unknown", username=tried[:40] or "(blank)", app=app_name,
              name=user.name if user else "Unknown user", role=user.role if user else "unknown")
        db.commit()
        raise HTTPException(status, message)

    if not user:
        fail(401, "That user name and password don't match. Check them and try again.", f'No such user name "{tried[:40]}"')
    if user.password_hash != S.hash_password(body.password):
        fail(401, "That user name and password don't match. Check them and try again.", "Wrong password")
    if not can_sign_in(user):
        fail(403, "This account has been switched off. Ask the central team.", "Account switched off")
    if client == "mis" and user.role not in WEB_ROLES:
        fail(403, "Agencies and waste collectors sign in on the mobile app.",
             "Tried to sign in to the web MIS with a mobile-app account")
    if client == "app" and user.role not in APP_ROLES:
        fail(403, "Super admins and power users sign in on the web MIS.",
             "Tried to sign in to the mobile app with a web account")
    out = issue(db, user, client, body.device)
    db.add(LoginEvent(user_id=user.id, at=S.now(), lat=body.lat, lng=body.lng, device=body.device[:40]))
    user.last_seen_at = S.now()
    A.set_user(user, client)
    A.act(db, "Sign-in", f"Signed in to the {'web MIS' if client == 'mis' else 'mobile app'}"
                         + (f" ({body.device[:40]})" if body.device else ""))
    db.commit()
    return {**out, "user": user_out(user, db)}


class RefreshIn(BaseModel):
    refresh_token: str


@router.post("/auth/refresh", summary="Swap a refresh token for a new access token")
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    user, sess = _live_session(db, _decode(body.refresh_token, "refresh"))
    return tokens(user, sess)


@router.post("/auth/logout", summary="Sign out: cancels this sign-in's tokens")
def logout(s=Depends(current_session), db: Session = Depends(get_db)):
    sess = db.get(AuthSession, s[1].id)
    sess.revoked_at = S.now()
    A.act(db, "Sign-out", f"Signed out of the {'web MIS' if sess.client == 'mis' else 'mobile app'}")
    db.commit()
    return {"ok": True}


@router.get("/auth/sessions", summary="My sign-ins that are still open")
def my_sessions(s=Depends(current_session), db: Session = Depends(get_db)):
    user, me = s
    rows = db.scalars(select(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None),
                                                AuthSession.expires_at > S.now()).order_by(AuthSession.id.desc()))
    return [session_out(x, me.jti) for x in rows]


def session_out(x: AuthSession, current: str | None = None) -> dict:
    return {"jti": x.jti, "client": x.client, "device": x.device, "issued_at": x.issued_at.isoformat(),
            "expires_at": x.expires_at.isoformat(), "revoked_at": x.revoked_at.isoformat() if x.revoked_at else None,
            "current": x.jti == current}


@router.get("/me", summary="The signed-in user, with their permissions")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return user_out(user, db)


class MeIn(BaseModel):
    name: str
    address: str = ""
    language: str = "English"


@router.patch("/me", summary="Update my name, address and language")
def update_me(body: MeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if len(body.name.strip()) < 2:
        raise HTTPException(400, "Enter your name.")
    u = db.get(User, user.id)
    u.name, u.address, u.language = body.name.strip()[:80], body.address.strip()[:255], body.language
    A.act(db, "Account", "Updated their profile")
    db.commit()
    return user_out(u, db)


PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


@router.post("/me/photo", summary="Change my profile photo")
def my_photo(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    from pathlib import Path
    ext = Path(file.filename or "photo.jpg").suffix.lower() or ".jpg"
    if ext not in PHOTO_TYPES:
        raise HTTPException(400, "Send a photo (JPG, PNG, WEBP or HEIC).")
    data = file.file.read(5 * 1024 * 1024 + 1)
    if not data:
        raise HTTPException(400, "The photo is empty.")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(400, "The photo is larger than 5 MB.")
    folder = BASE_DIR / "uploads"
    folder.mkdir(exist_ok=True)
    name = f"user-{user.id}-{secrets.token_hex(4)}{ext}"
    (folder / name).write_bytes(data)
    u = db.get(User, user.id)
    u.photo = f"/uploads/{name}"
    A.act(db, "Account", "Changed their profile photo")
    db.commit()
    return user_out(u, db)


class PasswordIn(BaseModel):
    current: str
    new: str


@router.post("/me/password", summary="Change my password; signs out my other devices")
def change_password(body: PasswordIn, s=Depends(current_session), db: Session = Depends(get_db)):
    user, sess = s
    u = db.get(User, user.id)
    if u.password_hash != S.hash_password(body.current):
        raise HTTPException(400, "Current password is incorrect.")
    if len(body.new) < 6:
        raise HTTPException(400, "Use at least 6 characters.")
    u.password_hash = S.hash_password(body.new)
    revoke_all(db, u.id, keep=sess.jti)
    A.act(db, "Account", "Changed their password; other devices signed out")
    db.commit()
    return {"ok": True}
