"""Numbers for the dashboards, CSV exports, and the audit and message logs.

Every /api/reports/* answer is an Apache ECharts dataset, so the front end can pass it
straight to a chart:  option.dataset = {dimensions, source}
Filters on all reports: from, to (dates, default the last 30 days), zone, partner.
A partner coordinator sees only their own partner's numbers.
"""
import csv
import io
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query as Q
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import services as S
from .auth import WEB_ROLES, admin, allowed, current_user
from .db import get_db
from .main import iso
from .models import (
    Answer, Collector, Event, Household, Material, Message, Notification, Partner, PickupItem, Query, Rating,
    Request, Routing, Send, User, Zone,
)

router = APIRouter(prefix="/api")
DONE = ("collected", "rated")


class Window:
    """The filters every report takes."""

    def __init__(self, date_from: date | None = Q(None, alias="from"), date_to: date | None = Q(None, alias="to"),
                 zone: int | None = None, partner: int | None = None, group: str = "day",
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
        # Agencies see their own figures; web users need the Reports module; collectors have no reports.
        if user.role == "collector" or (user.role in WEB_ROLES and not allowed(db, user, "reports")
                                        and not allowed(db, user, "whatsapp")):
            raise HTTPException(403, "Your role can't open reports.")
        today = S.now().date()
        self.end = date_to or today
        self.start = date_from or self.end - timedelta(days=29)
        if self.start > self.end:
            raise HTTPException(400, "The start date is after the end date.")
        if (self.end - self.start).days > 731:
            raise HTTPException(400, "Choose two years or less.")
        if group not in ("day", "week", "month"):
            raise HTTPException(400, "Group by day, week or month.")
        self.group, self.zone, self.user = group, zone, user
        self.partner = user.partner_id if user.role == "partner" else partner
        self.lo, self.hi = datetime.combine(self.start, time.min), datetime.combine(self.end + timedelta(days=1), time.min)

    def meta(self) -> dict:
        return {"from": self.start.isoformat(), "to": self.end.isoformat(), "group": self.group,
                "zone": self.zone, "partner": self.partner}

    def requests(self, db: Session) -> list[Request]:
        q = select(Request).where(Request.created_at >= self.lo, Request.created_at < self.hi)
        if self.zone:
            q = q.where(Request.zone_id == self.zone)
        if self.partner:
            q = q.where(Request.partner_id == self.partner)
        return list(db.scalars(q))

    def period(self, d: date | datetime) -> str:
        d = d.date() if isinstance(d, datetime) else d
        if self.group == "month":
            return d.strftime("%Y-%m")
        if self.group == "week":
            return (d - timedelta(days=d.weekday())).isoformat()  # the Monday
        return d.isoformat()

    def periods(self) -> list[str]:
        out, d = [], self.start
        while d <= self.end:
            p = self.period(d)
            if not out or out[-1] != p:
                out.append(p)
            d += timedelta(days=1)
        return out


def admin_only(w: Window):
    if w.user.role not in WEB_ROLES:
        raise HTTPException(403, "Only the central team can see this report.")


def dataset(w: Window, title: str, dimensions: list[str], source: list[list], **extra) -> dict:
    return {"title": title, **w.meta(), "dimensions": dimensions, "source": source, **extra}


def avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def hours(r: Request):
    return (r.collected_at - r.created_at).total_seconds() / 3600 if r.collected_at else None

# ---------------------------------------------------------------- reports

@router.get("/reports/requests", tags=["Reports (ECharts)"], summary="Requests, collections and kg per day, week or month")
def report_requests(w: Window = Depends(), db: Session = Depends(get_db)):
    rows = {p: [p, 0, 0, 0, 0.0] for p in w.periods()}
    for r in w.requests(db):
        row = rows.get(w.period(r.created_at))
        if not row:
            continue
        row[1] += 1
        if r.status in DONE:
            row[2] += 1
            row[4] = round(row[4] + (r.total_kg or 0), 1)
        if r.status == "cancelled":
            row[3] += 1
    return dataset(w, "Requests over time", ["period", "requests", "collected", "cancelled", "kg"], list(rows.values()))


@router.get("/reports/materials", tags=["Reports (ECharts)"], summary="Kg (or ₹ value) collected per waste type over time")
def report_materials(measure: str = "kg", w: Window = Depends(), db: Session = Depends(get_db)):
    if measure not in ("kg", "value"):
        raise HTTPException(400, "Measure kg or value.")
    mats = list(db.scalars(select(Material).order_by(Material.id)))
    col = {m.id: i + 1 for i, m in enumerate(mats)}
    rows = {p: [p] + [0.0] * len(mats) for p in w.periods()}
    for r in w.requests(db):
        if r.status not in DONE or not r.collected_at:
            continue
        row = rows.get(w.period(r.created_at))
        for it in r.weighed if row else []:
            v = it.kg * (it.material.rate_per_kg if measure == "value" else 1)
            row[col[it.material_id]] = round(row[col[it.material_id]] + v, 1)
    note = "Value uses today's rate per kg." if measure == "value" else None
    return dataset(w, f"{'Value (₹)' if measure == 'value' else 'Kg'} by waste type", ["period"] + [m.name for m in mats],
                   list(rows.values()), note=note)


@router.get("/reports/partners", tags=["Reports (ECharts)"], summary="Partner performance: denials, speed, ratings")
def report_partners(w: Window = Depends(), db: Session = Depends(get_db)):
    admin_only(w)
    reqs = w.requests(db)
    src = []
    for p in db.scalars(select(Partner).order_by(Partner.id)):
        routed = list(db.scalars(select(Routing).where(Routing.partner_id == p.id, Routing.routed_at >= w.lo, Routing.routed_at < w.hi)))
        mine = [r for r in reqs if r.partner_id == p.id]
        done = [r for r in mine if r.status in DONE]
        on_time = [r for r in done if not S.late(r, r.collected_at)]
        src.append([p.name, len(routed), sum(1 for x in routed if x.response == "denied"), len(done),
                    round(sum(r.total_kg or 0 for r in done), 1), avg([hours(r) for r in done]),
                    round(100 * len(on_time) / len(done)) if done else None,
                    avg([r.rating.punctuality for r in done if r.rating]), avg([r.rating.behaviour for r in done if r.rating])])
    return dataset(w, "Partner performance", ["partner", "routed", "denied", "collected", "kg", "avg_hours",
                                              "on_time_pct", "punctuality", "behaviour"], src)


@router.get("/reports/collectors", tags=["Reports (ECharts)"], summary="Pickups, kg and ratings per collector")
def report_collectors(w: Window = Depends(), db: Session = Depends(get_db)):
    reqs = [r for r in w.requests(db) if r.collector_id]
    q = select(Collector).order_by(Collector.code)
    if w.partner:
        q = q.where(Collector.partner_id == w.partner)
    src = []
    for c in db.scalars(q):
        done = [r for r in reqs if r.collector_id == c.id and r.status in DONE]
        src.append([c.name, c.partner.name, len(done), round(sum(r.total_kg or 0 for r in done), 1),
                    avg([r.rating.punctuality for r in done if r.rating]), avg([r.rating.behaviour for r in done if r.rating]),
                    c.active])
    return dataset(w, "Collectors", ["collector", "partner", "pickups", "kg", "punctuality", "behaviour", "active"], src)


@router.get("/reports/zones", tags=["Reports (ECharts)"], summary="Requests, pending and kg per zone, with map points")
def report_zones(w: Window = Depends(), db: Session = Depends(get_db)):
    admin_only(w)
    reqs = w.requests(db)
    src = []
    for z in db.scalars(select(Zone).order_by(Zone.no)):
        zr = [r for r in reqs if r.zone_id == z.id]
        hh = db.scalar(select(func.count()).select_from(Household).where(Household.zone_id == z.id)) or 0
        src.append([z.name, len(zr), sum(1 for r in zr if r.status in DONE), sum(1 for r in zr if r.status in S.OPEN),
                    round(sum(r.total_kg or 0 for r in zr if r.status in DONE), 1), hh, z.lat, z.lng])
    return dataset(w, "Zones", ["zone", "requests", "collected", "pending", "kg", "households", "lat", "lng"], src)


@router.get("/reports/turnaround", tags=["Reports (ECharts)"], summary="How long collection took (72-hour target)")
def report_turnaround(w: Window = Depends(), db: Session = Depends(get_db)):
    buckets = {"Under 24 h": 0, "24–48 h": 0, "48–72 h": 0, "Over 72 h": 0}
    for r in w.requests(db):
        h = hours(r) if r.status in DONE else None
        if h is not None:
            buckets["Under 24 h" if h < 24 else "24–48 h" if h < 48 else "48–72 h" if h < 72 else "Over 72 h"] += 1
    return dataset(w, "Time to collect", ["bucket", "requests"], [[k, v] for k, v in buckets.items()])


@router.get("/reports/ratings", tags=["Reports (ECharts)"], summary="How households scored punctuality and behaviour (1–5)")
def report_ratings(w: Window = Depends(), db: Session = Depends(get_db)):
    ids = {r.id for r in w.requests(db)}
    rs = [x for x in db.scalars(select(Rating).where(Rating.created_at >= w.lo, Rating.created_at < w.hi)) if x.request_id in ids]
    src = [[n, sum(1 for x in rs if x.punctuality == n), sum(1 for x in rs if x.behaviour == n)] for n in range(1, 6)]
    return dataset(w, "Ratings", ["score", "punctuality", "behaviour"], src)


@router.get("/reports/engagement", tags=["Reports (ECharts)"], summary="WhatsApp use, questions answered and queries over time")
def report_engagement(w: Window = Depends(), db: Session = Depends(get_db)):
    admin_only(w)
    rows = {p: [p, set(), 0, 0, 0, 0] for p in w.periods()}
    for m in db.scalars(select(Message).where(Message.direction == "in", Message.created_at >= w.lo, Message.created_at < w.hi)):
        row = rows.get(w.period(m.created_at))
        if row:
            row[1].add(m.household_id)
            row[2] += 1
    for s in db.scalars(select(Send).where(Send.sent_at >= w.lo, Send.sent_at < w.hi)):
        if (row := rows.get(w.period(s.sent_at))):
            row[3] += 1
    for a in db.scalars(select(Answer).where(Answer.answered_at >= w.lo, Answer.answered_at < w.hi)):
        if (row := rows.get(w.period(a.answered_at))):
            row[4] += 1
    for q in db.scalars(select(Query).where(Query.created_at >= w.lo, Query.created_at < w.hi)):
        if (row := rows.get(w.period(q.created_at))):
            row[5] += 1
    src = [[p, len(r[1]), r[2], r[3], r[4], r[5]] for p, r in rows.items()]
    return dataset(w, "WhatsApp engagement", ["period", "households", "messages_in", "questionnaires_sent", "answers", "queries"], src)

# ---------------------------------------------------------------- CSV exports

def _requests_rows(w: Window, db: Session):
    yield ["code", "created", "zone", "partner", "collector", "status", "est_kg", "total_kg", "scheduled", "collected",
           "hours_to_collect", "punctuality", "behaviour", "cancel_reason"]
    for r in sorted(w.requests(db), key=lambda r: r.id):
        yield [r.code, iso(r.created_at), r.zone.name, r.partner.name if r.partner else "", r.collector.name if r.collector else "",
               r.status, r.est_kg, r.total_kg, iso(r.scheduled_at), iso(r.collected_at),
               round(hours(r), 1) if hours(r) is not None else "", r.rating.punctuality if r.rating else "",
               r.rating.behaviour if r.rating else "", r.cancel_reason]


def _weights_rows(w: Window, db: Session):
    yield ["request", "collected", "zone", "partner", "waste_type", "kg", "rate_per_kg_today"]
    for r in sorted(w.requests(db), key=lambda r: r.id):
        for it in r.weighed:
            yield [r.code, iso(r.collected_at), r.zone.name, r.partner.name if r.partner else "", it.material.name, it.kg,
                   it.material.rate_per_kg]


def _households_rows(w: Window, db: Session):
    yield ["code", "phone", "language", "age_band", "gender", "zone", "dwelling", "joined", "questions_ok", "requests"]
    for h in db.scalars(select(Household).where(Household.created_at < w.hi).order_by(Household.id)):
        if w.zone and h.zone_id != w.zone:
            continue
        n = db.scalar(select(func.count()).select_from(Request).where(Request.household_id == h.id)) or 0
        yield [h.code, S.mask_phone(h.phone), h.language, h.age_band, h.gender, h.zone.name if h.zone else "", h.dwelling,
               iso(h.created_at), bool(h.consent_questions_at) and not h.questions_opted_out, n]


def _answers_rows(w: Window, db: Session):
    yield ["household", "age_band", "gender", "zone", "question", "answer", "answered"]
    for a in db.scalars(select(Answer).where(Answer.answered_at >= w.lo, Answer.answered_at < w.hi).order_by(Answer.id)):
        h = db.get(Household, a.household_id)
        yield [h.code, h.age_band, h.gender, h.zone.name if h.zone else "", a.question.text, a.answer, iso(a.answered_at)]


def _queries_rows(w: Window, db: Session):
    yield ["code", "household", "topic", "status", "asked", "answered", "closed", "text"]
    for q in db.scalars(select(Query).where(Query.created_at >= w.lo, Query.created_at < w.hi).order_by(Query.id)):
        yield [q.code, q.household.code, q.topic, q.status, iso(q.created_at), iso(q.answered_at), iso(q.closed_at), q.text]


def _collectors_rows(w: Window, db: Session):
    rep = report_collectors(w, db)
    yield rep["dimensions"]
    yield from rep["source"]


def _partners_rows(w: Window, db: Session):
    rep = report_partners(w, db)
    yield rep["dimensions"]
    yield from rep["source"]


EXPORTS = {"requests": _requests_rows, "weights": _weights_rows, "households": _households_rows, "answers": _answers_rows,
           "queries": _queries_rows, "collectors": _collectors_rows, "partners": _partners_rows}


@router.get("/exports/{name}.csv", tags=["Reports (ECharts)"],
            summary="Download requests, weights, households, answers, queries, collectors or partners as CSV")
def export_csv(name: str, w: Window = Depends(), db: Session = Depends(get_db)):
    admin_only(w)
    if name not in EXPORTS:
        raise HTTPException(404, f"Exports: {', '.join(EXPORTS)}.")
    buf = io.StringIO()
    buf.write("﻿")  # so Excel reads it as UTF-8
    wr = csv.writer(buf)
    for row in EXPORTS[name](w, db):
        wr.writerow(["" if v is None else v for v in row])
    fname = f"pride-{name}-{w.start}-to-{w.end}.csv"
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{fname}"'})

# ---------------------------------------------------------------- logs

@router.get("/audit", tags=["Logs"], summary="Audit trail: who did what, with filters and paging")
def audit(q: str = "", actor: str = "", request_id: int | None = None, page: int = 1, size: int = 50,
          w: Window = Depends(), db: Session = Depends(get_db)):
    if w.user.role != "superadmin":
        raise HTTPException(403, "Only the super admin can see the audit trail.")
    sel = select(Event).where(Event.at >= w.lo, Event.at < w.hi)
    if q:
        sel = sel.where(Event.text.contains(q) | Event.actor.contains(q))
    if actor:
        sel = sel.where(Event.actor == actor)
    if request_id:
        sel = sel.where(Event.request_id == request_id)
    total = db.scalar(select(func.count()).select_from(sel.subquery())) or 0
    size = max(1, min(size, 200))
    rows = db.scalars(sel.order_by(Event.id.desc()).offset((max(page, 1) - 1) * size).limit(size))
    return {"total": total, "page": page, "size": size,
            "rows": [{"at": iso(e.at), "actor": e.actor, "text": e.text, "request_id": e.request_id} for e in rows]}


@router.get("/notifications", tags=["Logs"], summary="Every WhatsApp and app message sent, with delivery status")
def notifications(channel: str = "", status: str = "", request_id: int | None = None, page: int = 1, size: int = 50,
                  w: Window = Depends(), db: Session = Depends(get_db)):
    admin_only(w)
    sel = select(Notification).where(Notification.created_at >= w.lo, Notification.created_at < w.hi)
    if channel:
        sel = sel.where(Notification.channel == channel)
    if status:
        sel = sel.where(Notification.status == status)
    if request_id:
        sel = sel.where(Notification.request_id == request_id)
    total = db.scalar(select(func.count()).select_from(sel.subquery())) or 0
    size = max(1, min(size, 200))
    rows = db.scalars(sel.order_by(Notification.id.desc()).offset((max(page, 1) - 1) * size).limit(size))
    return {"total": total, "page": page, "size": size,
            "rows": [{"id": n.id, "at": iso(n.created_at), "channel": n.channel, "to": n.recipient_type,
                      "recipient": S.mask_phone(n.recipient) if n.channel != "app" else n.recipient, "title": n.title,
                      "body": n.body, "status": n.status, "request_id": n.request_id, "read": n.read_at is not None}
                     for n in rows]}
