"""The activity log: who did what, when, from which app and IP address.

Every API call passes through `ActivityMiddleware`, which notes the caller's IP address and
device. Sign-in then fills in who the caller is. Code that does something worth recording
calls `act(...)`. A change made through the API that nothing recorded explicitly is still
logged by the middleware, with the endpoint's own description, so nothing is missed.

Passwords and OTPs are never written here: `mask()` hides any OTP in a message body.
"""
import re
from contextvars import ContextVar
from datetime import datetime

from sqlalchemy.orm import Session

from .models import Activity

CTX: ContextVar[dict | None] = ContextVar("pride_activity", default=None)
APP_OF = {"mis": "Web MIS", "app": "Mobile app"}
ROLE_APP = {"superadmin": "Web MIS", "power": "Web MIS", "partner": "Mobile app", "collector": "Mobile app"}
KINDS = ["Sign-in", "Sign-in failed", "Sign-out", "Request", "Assignment", "Pickup", "OTP", "Collection",
         "WhatsApp sent", "Notification sent", "Alert", "Admin change", "Account", "Questions", "Documents", "Export"]
_OTP = re.compile(r"(OTP[^.\n]*?\bis )\d{4,6}", re.I)


def mask(text: str) -> str:
    """Hide a one-time code in a message before it is logged or shown in the MIS."""
    return _OTP.sub(lambda m: m.group(1) + "••••", text or "")


def context() -> dict:
    return CTX.get() or {}


def set_user(user, client: str | None = None):
    """Called once the caller is known (a valid token, or a successful sign-in)."""
    c = CTX.get()
    if c is not None:
        c["user"] = {"id": user.id, "username": user.username, "name": user.name, "role": user.role}
        c["app"] = APP_OF.get(client or "", ROLE_APP.get(user.role, "Web MIS"))


def act(db: Session, kind: str, detail: str, request=None, *, who: str = "user", name: str = "",
        username: str = "", role: str = "", app: str = "", at: datetime | None = None):
    """Add one activity entry.

    who="user"       the signed-in caller (the default), with their IP address
    who="platform"   something the platform did by itself: a message, a notification, an alert
    who="household"  a household acting on WhatsApp; pass its name
    who="unknown"    a failed sign-in; pass the user name that was tried
    """
    c = context()
    u = c.get("user") if who == "user" else None
    c["logged"] = True
    if who == "platform":
        row = dict(username="system", name="Platform", role="system", app="Platform", ip="")
    elif who == "household":
        row = dict(username="", name=name or "Household", role="household", app="WhatsApp", ip="")
    elif u:
        row = dict(user_id=u["id"], username=u["username"], name=u["name"], role=u["role"],
                   app=app or c.get("app", ""), ip=c.get("ip", ""), agent=c.get("agent", ""))
    else:  # not signed in: a failed sign-in, or a script such as the seed
        row = dict(username=username, name=name or "System", role=role or ("unknown" if who == "unknown" else "system"),
                   app=app or c.get("app", "") or "Platform", ip=c.get("ip", ""), agent=c.get("agent", ""))
    rid = getattr(request, "id", request)
    db.add(Activity(at=at or datetime.now().replace(microsecond=0), kind=kind[:24], detail=mask(detail)[:500],
                    request_id=rid, **row))


def client_ip(scope) -> str:
    """The caller's address. Behind our own Apache (which calls from this machine) the real
    address is the last entry Apache added to X-Forwarded-For."""
    peer = (scope.get("client") or ("", 0))[0]
    if peer in ("127.0.0.1", "::1", "localhost"):
        for k, v in scope.get("headers", []):
            if k == b"x-forwarded-for":
                parts = [p.strip() for p in v.decode("latin-1").split(",") if p.strip()]
                if parts:
                    return parts[-1][:45]
    return peer[:45]


# Calls that change nothing worth an entry of their own, or that write their own entries.
QUIET = ("/api/login", "/api/auth/", "/api/routing/", "/api/wa/", "/api/webhooks/", "/api/collector/pickups/",
         "/api/me/notifications")


class ActivityMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope.get("path", "").startswith("/api"):
            return await self.app(scope, receive, send)
        agent = next((v.decode("latin-1") for k, v in scope.get("headers", []) if k == b"user-agent"), "")
        info = {"ip": client_ip(scope), "agent": agent[:160], "user": None, "app": "", "logged": False, "status": 0}
        token = CTX.set(info)

        async def send2(message):
            if message["type"] == "http.response.start":
                info["status"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send2)
        finally:
            CTX.reset(token)
        path, method = scope["path"], scope["method"]
        if (method in ("POST", "PUT", "PATCH", "DELETE") and info["user"] and not info["logged"]
                and 200 <= info["status"] < 300 and not path.startswith(QUIET)):
            route = scope.get("route")
            what = getattr(route, "summary", None) or (getattr(route, "name", "") or "").replace("_", " ").capitalize()
            self.fallback(info, f"{what or method} ({method} {path})")

    @staticmethod
    def fallback(info: dict, detail: str):
        from .db import SessionLocal
        db = SessionLocal()
        try:
            token = CTX.set(info)
            act(db, "Admin change" if info["app"] == "Web MIS" else "Account", detail)
            CTX.reset(token)
            db.commit()
        except Exception:  # the log must never break a call that already succeeded
            db.rollback()
        finally:
            db.close()
