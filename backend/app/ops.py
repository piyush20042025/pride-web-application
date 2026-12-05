"""Live operations and administration for the web MIS, and in-app notifications for every user.

    /api/me/notifications   what the platform told me (the mobile app shows these as phone notifications)
    /api/live               collectors on a trip now, and every open pickup with its current step
    /api/roles              what a power user may do in each module (super admin)
    /api/settings           OTP, acknowledgement and tracking settings (super admin)
    /api/activity           the activity log: who did what, when, from which app and IP address (super admin)
"""
import csv
import io
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import activity as A
from . import services as S
from .auth import MODULES, POWER_DEFAULT, ROLES, SUPER_ONLY, admin, current_user, permissions, superadmin
from .db import get_db
from .main import iso, trip_out
from .models import Activity, Notification, Request, RolePermission, Setting, Trip, User

router = APIRouter(prefix="/api")

# ---------------------------------------------------------------- my notifications

@router.get("/me/notifications", tags=["Notifications"], summary="My app notifications; `after` returns only newer ones")
def my_notifications(after: int = 0, limit: int = 50, user: User = Depends(current_user), db: Session = Depends(get_db)):
    mine = (Notification.user_id == user.id, Notification.channel == "app")
    sel = select(Notification).where(*mine, Notification.id > after).order_by(Notification.id.desc()).limit(max(1, min(limit, 200)))
    rows = []
    for n in db.scalars(sel):
        code = db.scalar(select(Request.code).where(Request.id == n.request_id)) if n.request_id else None
        rows.append({"id": n.id, "title": n.title, "body": n.body, "request_id": n.request_id, "code": code,
                     "at": iso(n.created_at), "read": n.read_at is not None})
    unread = db.scalar(select(func.count()).select_from(Notification).where(*mine, Notification.read_at.is_(None))) or 0
    return {"unread": unread, "rows": rows, "latest": db.scalar(select(func.max(Notification.id)).where(*mine)) or 0}


class ReadIn(BaseModel):
    ids: list[int] = []  # empty: mark all as read


@router.post("/me/notifications/read", tags=["Notifications"], summary="Mark my notifications as read")
def read_notifications(body: ReadIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    sel = select(Notification).where(Notification.user_id == user.id, Notification.channel == "app", Notification.read_at.is_(None))
    if body.ids:
        sel = sel.where(Notification.id.in_(body.ids))
    for n in db.scalars(sel):
        n.read_at = S.now()
    db.commit()
    return {"ok": True}

# ---------------------------------------------------------------- live map

def minutes_in_step(r: Request, at: datetime) -> int:
    since = {"new": r.created_at, "with_partner": r.routed_at, "assigned": r.assigned_at, "acknowledged": r.acknowledged_at,
             "on_the_way": r.started_at, "arrived": r.arrived_at}.get(S.step(r)) or r.created_at
    return max(0, round((at - since).total_seconds() / 60))


@router.get("/live", tags=["Live map"], summary="Collectors on a trip now, and every open pickup with its step")
def live(zone: int | None = None, partner: int | None = None, user: User = Depends(admin), db: Session = Depends(get_db)):
    S.refresh_late_alerts(db)
    at = S.now()
    sel = select(Request).where(Request.status.in_(S.OPEN))
    if zone:
        sel = sel.where(Request.zone_id == zone)
    if partner:
        sel = sel.where(Request.partner_id == partner)
    trips, board = [], []
    for r in db.scalars(sel.order_by(Request.created_at)):
        step = S.step(r)
        row = {"id": r.id, "code": r.code, "step": step, "step_label": S.STEP_LABEL[step], "minutes": minutes_in_step(r, at),
               "household": r.household.name or "Household", "zone": r.zone.name,
               "partner": r.partner.name if r.partner else None, "collector": r.collector.name if r.collector else None,
               "scheduled_at": iso(r.scheduled_at), "late": S.late(r, at), "lat": r.lat, "lng": r.lng}
        board.append(row)
        if step in ("on_the_way", "arrived"):
            t = S.open_trip(db, r)
            if t:
                seen = round((at - t.last_at).total_seconds()) if t.last_at else None
                trips.append({**row, "trip": trip_out(db, t), "collector_code": r.collector.code,
                              "collector_phone": r.collector.phone, "seen_seconds_ago": seen,
                              "materials": [i.material.name for i in r.items], "address": r.address})
    order = {s: i for i, s in enumerate(reversed(S.STEPS))}
    board.sort(key=lambda b: (order.get(b["step"], 99), -b["minutes"]))
    counts = {s: sum(1 for b in board if b["step"] == s) for s in S.STEPS[:6]}
    return {"at": iso(at), "trips": trips, "board": board, "counts": counts,
            "refresh_seconds": max(5, S.setting(db, "track_seconds"))}

# ---------------------------------------------------------------- roles and permissions

LEVELS = ("none", "view", "edit")


def roles_out(db: Session) -> dict:
    counts = dict(db.execute(select(User.role, func.count()).where(User.active).group_by(User.role)).all())
    return {
        "modules": [{"key": k, "name": n, "super_only": k in SUPER_ONLY} for k, n in MODULES],
        "roles": [{"key": k, "name": n, "where": "Web MIS" if k in ("superadmin", "power") else "Mobile app",
                   "users": counts.get(k, 0)} for k, n in ROLES.items()],
        "levels": LEVELS,
        "permissions": {"superadmin": permissions(db, "superadmin"), "power": permissions(db, "power")},
        "defaults": {"power": {**POWER_DEFAULT, **{m: "none" for m in SUPER_ONLY}}},
        "mobile": {
            "partner": ["See the pickups sent to the agency", "Assign a pickup to one of its collectors, or deny it",
                        "Follow each collector's progress", "Send the household a new OTP", "Correct weights within a week",
                        "Add collectors and reset their app passwords"],
            "collector": ["Get a notification for each pickup", "Acknowledge or say \"I can't go\"",
                          "Start the journey with the road route", "Check the household's OTP", "Record what was collected"],
        },
    }


@router.get("/roles", tags=["Roles and permissions"], summary="The four roles and what a power user may do in each module")
def roles(user: User = Depends(superadmin), db: Session = Depends(get_db)):
    return roles_out(db)


@router.put("/roles/power", tags=["Roles and permissions"], summary="Set the power user's level in each module")
def set_power(body: dict[str, str], user: User = Depends(superadmin), db: Session = Depends(get_db)):
    names = dict(MODULES)
    before = permissions(db, "power")
    changed = []
    for module, level in body.items():
        if module not in names or level not in LEVELS:
            raise HTTPException(400, f"Unknown module or level: {module} = {level}.")
        if module in SUPER_ONLY and level != "none":
            raise HTTPException(400, f"{names[module]} is for the super admin only.")
        row = db.scalar(select(RolePermission).where(RolePermission.role == "power", RolePermission.module == module))
        if not row:
            row = RolePermission(role="power", module=module)
            db.add(row)
        row.level = level
        if before.get(module) != level:
            changed.append(f"{names[module]}: {before.get(module)} → {level}")
    if changed:
        A.act(db, "Admin change", "Changed the power user's permissions. " + "; ".join(changed))
    db.commit()
    return roles_out(db)

# ---------------------------------------------------------------- settings

def settings_out(db: Session) -> list[dict]:
    return [{"name": k, "label": label, "value": S.setting(db, k), "default": default, "min": lo, "max": hi}
            for k, (default, lo, hi, label) in S.SETTINGS.items()]


@router.get("/settings", tags=["Settings"], summary="OTP, acknowledgement and tracking settings")
def get_settings(user: User = Depends(admin), db: Session = Depends(get_db)):
    return settings_out(db)


@router.put("/settings", tags=["Settings"], summary="Change settings")
def put_settings(body: dict[str, int], user: User = Depends(admin), db: Session = Depends(get_db)):
    changed = []
    for name, value in body.items():
        if name not in S.SETTINGS:
            raise HTTPException(400, f"Unknown setting: {name}.")
        default, lo, hi, label = S.SETTINGS[name]
        if not lo <= value <= hi:
            raise HTTPException(400, f"{label}: enter a number from {lo} to {hi}.")
        old = S.setting(db, name)
        row = db.get(Setting, name)
        if not row:
            row = Setting(name=name, value=str(value))
            db.add(row)
        row.value = str(value)
        if old != value:
            changed.append(f"{label}: {old} → {value}")
    if changed:
        A.act(db, "Admin change", "Changed settings. " + "; ".join(changed))
    db.commit()
    return settings_out(db)

# ---------------------------------------------------------------- activity log (super admin only)

def _when(text: str, end: bool = False) -> datetime | None:
    if not text:
        return None
    try:
        d = datetime.fromisoformat(text.replace("Z", ""))
    except ValueError:
        raise HTTPException(400, "Dates look like 2026-11-22 or 2026-11-22T14:30.")
    if len(text) <= 10 and end:  # a date without a time: to the end of that day
        d += timedelta(days=1)
    return d


def activity_query(db: Session, date_from: str, date_to: str, user: str, app: str, kind: str, q: str, request_id: int | None):
    lo, hi = _when(date_from), _when(date_to, end=True)
    sel = select(Activity)
    if lo:
        sel = sel.where(Activity.at >= lo)
    if hi:
        sel = sel.where(Activity.at < hi if len(date_to) <= 10 else Activity.at <= hi)
    if user:
        sel = sel.where(Activity.user_id == int(user)) if user.isdigit() else sel.where(Activity.username == user)
    if app:
        sel = sel.where(Activity.app == app)
    if request_id:
        sel = sel.where(Activity.request_id == request_id)
    if q:
        sel = sel.where(Activity.detail.contains(q) | Activity.name.contains(q) | Activity.username.contains(q)
                        | Activity.ip.contains(q))
    return sel, (sel.where(Activity.kind == kind) if kind else sel)


def activity_row(a: Activity, code: str | None) -> dict:
    return {"id": a.id, "at": iso(a.at), "user_id": a.user_id, "username": a.username, "name": a.name, "role": a.role,
            "role_name": ROLES.get(a.role, {"household": "Household", "system": "Platform", "unknown": "Unknown"}.get(a.role, a.role)),
            "app": a.app, "ip": a.ip, "agent": a.agent, "kind": a.kind, "detail": a.detail, "request_id": a.request_id, "code": code}


@router.get("/activity", tags=["Activity log"], summary="Who did what, when, from which app and IP address")
def activity(date_from: str = "", date_to: str = "", user: str = "", app: str = "", kind: str = "", q: str = "",
             request_id: int | None = None, page: int = 1, size: int = 50,
             me: User = Depends(superadmin), db: Session = Depends(get_db)):
    base, sel = activity_query(db, date_from, date_to, user, app, kind, q, request_id)
    total = db.scalar(select(func.count()).select_from(sel.subquery())) or 0
    size = max(1, min(size, 200))
    rows = list(db.scalars(sel.order_by(Activity.id.desc()).offset((max(page, 1) - 1) * size).limit(size)))
    codes = dict(db.execute(select(Request.id, Request.code).where(Request.id.in_({a.request_id for a in rows if a.request_id}))).all()) \
        if rows else {}
    sub = base.subquery()
    by_kind = dict(db.execute(select(sub.c.kind, func.count()).group_by(sub.c.kind)).all())
    people = [{"id": u.id, "username": u.username, "name": u.name, "role": u.role, "role_name": ROLES.get(u.role, u.role)}
              for u in db.scalars(select(User).order_by(User.role, User.name))]
    return {"total": total, "page": max(page, 1), "size": size, "rows": [activity_row(a, codes.get(a.request_id)) for a in rows],
            "by_kind": [{"kind": k, "count": by_kind[k]} for k in sorted(by_kind, key=lambda k: -by_kind[k])],
            "all": sum(by_kind.values()), "kinds": A.KINDS, "apps": ["Web MIS", "Mobile app", "WhatsApp", "Platform"],
            "users": people}


@router.get("/activity.csv", tags=["Activity log"], summary="The filtered activity log as a CSV file (the export is itself logged)")
def activity_csv(date_from: str = "", date_to: str = "", user: str = "", app: str = "", kind: str = "", q: str = "",
                 me: User = Depends(superadmin), db: Session = Depends(get_db)):
    _, sel = activity_query(db, date_from, date_to, user, app, kind, q, None)
    rows = list(db.scalars(sel.order_by(Activity.id.desc()).limit(20000)))
    codes = dict(db.execute(select(Request.id, Request.code)).all())
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Date and time", "User name", "Name", "Role", "App", "IP address", "Action", "Details", "Request"])
    for a in rows:
        w.writerow([a.at.isoformat(sep=" "), a.username, a.name, a.role, a.app, a.ip, a.kind, a.detail, codes.get(a.request_id, "")])
    filters = ", ".join(f"{k} {v}" for k, v in (("from", date_from), ("to", date_to), ("user", user), ("app", app),
                                                 ("action", kind), ("search", q)) if v) or "no filters"
    A.act(db, "Export", f"Exported {len(rows)} activity entries to CSV ({filters})")
    db.commit()
    return StreamingResponse(iter(["﻿" + buf.getvalue()]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="pride-activity-log.csv"'})
