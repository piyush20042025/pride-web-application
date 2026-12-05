"""Create the tables and fill them with sample data for the prototype.

    python -m app.seed          # only if the database is empty
    python -m app.seed --reset  # drop everything and start again
"""
import json
import random
import sys
from datetime import date, datetime, timedelta

from sqlalchemy import select

from . import services as S
from .db import Base, SessionLocal, engine
from .models import (
    Alert, Answer, Assignment, Collector, Event, Festival, HelpArticle, Household, Material, Message, Notification, Partner,
    PersonaTrait, PickupItem, Question, QuestionSet, Rating, Request, RequestItem, Routing, Send, SetQuestion, User, Zone,
)

R = random.Random(42)

ZONES = [
    (1, "pbn", "Pattabhiramnagar", 12.9270, 77.5840),
    (2, "dml", "Domlur", 12.9609, 77.6387),
    (3, "krp", "KR Puram", 13.0077, 77.6950),
    (4, "jpn", "JP Nagar", 12.9077, 77.5851),
    (5, "mhl", "Mahalakshmi Layout", 13.0137, 77.5440),
]
# Sample rates for the prototype; the real ones are fixed each month.
MATERIALS = [
    ("clothes", "Old clothes and textiles", False, 0),
    ("plastic", "Plastics", False, 0),
    ("paper", "Paper and cardboard", True, 8),
    ("metal", "Metals", True, 25),
    ("glass", "Glass bottles", False, 0),
    ("ewaste", "E-waste", False, 0),
]
PARTNERS = [
    ("PT-01", "JP Nagar Waste Pickers' Collective", "Waste-picker collective", "+91 80000 11001", "14, 15th Cross, JP Nagar 3rd Phase", [4, 1], None),
    ("PT-02", "Domlur SHG Collection Team", "Self-help group", "+91 80000 11002", "3, Amarjyothi Layout, Domlur", [2, 3], "ewaste"),
    ("PT-03", "Mahalakshmi Layout DWCC", "DWCC", "+91 80000 11003", "88, 2nd Stage, Mahalakshmi Layout", [5, 1], None),
]
COLLECTORS = [  # code, name, address, zone, second zone, partner
    ("WC-01", "Shravan Kumar", "12, 3rd Cross, JP Nagar 2nd Phase", 4, 1, "PT-01"),
    ("WC-02", "Lakshmamma", "45, 9th Main, JP Nagar 6th Phase", 4, None, "PT-01"),
    ("WC-03", "Muniraju", "7, Domlur Layout", 2, None, "PT-02"),
    ("WC-04", "Shabana B.", "21, 4th Cross, Pattabhiramnagar", 1, 4, "PT-01"),
    ("WC-05", "Ramesh K.", "3, Old Madras Road, KR Puram", 3, None, "PT-02"),
    ("WC-06", "Gowramma", "88, 2nd Stage, Mahalakshmi Layout", 5, None, "PT-03"),
    ("WC-07", "Anand S.", "16, 24th Main, JP Nagar", 4, None, "PT-01"),
    ("WC-08", "Fathima Z.", "5, HAL 2nd Stage, Domlur", 2, 3, "PT-02"),
    ("WC-09", "Krishnappa", "19, TC Palya Road, KR Puram", 3, None, "PT-02"),
    ("WC-10", "Manjula R.", "30, 1st Main, Pattabhiramnagar", 1, None, "PT-01"),
    ("WC-11", "Venkatesh", "64, 6th Cross, Mahalakshmi Layout", 5, 1, "PT-03"),
    ("WC-12", "Saroja", "11, Amarjyothi Layout, Domlur", 2, None, "PT-02"),
]
HOUSEHOLDS = [
    "Kavya Shetty", "Kiran Desai", "Sushma Rao", "Imran Sheikh", "Divya Menon", "Nitin Patel", "Ananya Iyer",
    "Rohit Gowda", "Meera Nair", "Farhan Ali", "Pooja Hegde", "Suresh Babu", "Deepa Kulkarni", "Arjun Reddy",
    "Lata Murthy", "Vikram Joshi", "Nandini Rao", "Joseph D'Souza", "Shruthi K.", "Prakash N.", "Asha Pillai",
    "Gautam Sen", "Rekha S.", "Harish Kumar", "Bhavana M.", "Sameer Khan", "Uma Shankar", "Tara Bhat",
    "Mohan Das", "Leela George", "Ritu Sharma", "Abdul Rahman", "Geetha Krishnan", "Varun Shetty", "Sneha Patil",
    "Ramya Gowda",
]
STREETS = {
    1: ["4th Cross, Pattabhiramnagar", "11th Main, Jayanagar 5th Block", "27th Cross, Pattabhiramnagar"],
    2: ["Domlur Layout", "HAL 2nd Stage, Domlur", "Amarjyothi Layout"],
    3: ["TC Palya Road, KR Puram", "Old Madras Road, KR Puram", "Ramamurthy Nagar Main Road"],
    4: ["15th Cross, JP Nagar 2nd Phase", "24th Main, JP Nagar 6th Phase", "Puttenahalli Main Road, JP Nagar"],
    5: ["2nd Stage, Mahalakshmi Layout", "6th Cross, Mahalakshmi Layout", "Nandini Layout"],
}
AGES = ["18–25", "26–40", "26–40", "41–60", "41–60", "60+", ""]
GENDERS = ["Woman", "Woman", "Man", "Man", ""]
QUESTIONS = [
    ("How do you usually get rid of old clothes?", ["Give to domestic help", "Give to an NGO or charity", "Sell or exchange", "Put out with garbage"], "Old clothes"),
    ("Do you clear out more than usual before festivals?", ["Yes, a lot more", "A little more", "No difference"], "Festival clear-out"),
    ("What matters most to you in a pickup service?", ["Reliable timing", "A fair price", "Knowing where it goes", "Less effort for me"], "What matters most"),
    ("Would a voice note or a call-back be easier than typing?", ["Voice note", "Call-back", "Typing is fine"], "Prefers"),
    ("Would you give clothes to waste pickers if you could see where they go?", ["Yes", "Maybe", "No"], "Open to giving clothes"),
    ("Would a reward or voucher bring you back to the service?", ["Yes", "Maybe", "No"], "Interested in rewards"),
    ("Who in your home decides what to throw away?", ["Me", "Another family member", "Domestic help", "Our apartment office"], "Decides on disposal"),
    ("Would a fair price per kg bring you to this service?", ["Yes", "Maybe", "No"], "Price matters"),
]
HELP = [
    ("What type of waste is collected", [
        "Collected: old clothes and textiles, plastics (not multi-layered wrappers), newspaper, magazines and cardboard, metals (aluminium, iron, copper, old utensils), glass bottles and hair.",
        "Old appliances and e-waste go through designated partner SHGs only.",
        "Not collected: footwear, multi-layered confectionery wrappers (MLP) and undergarments.",
        "Clothes are handled separately: tell the household where they will go."]),
    ("SOP for waste collection", [
        "Confirm the slot with the household before the collector leaves.",
        "Collectors carry their TSS ID card, wear the uniform and the safety kit.",
        "Check the waste is dry and segregated; politely refuse items that are not collected.",
        "Weigh the material in front of the household and record the kg in the app.",
        "Deliver to the DWCC the same day."]),
    ("How to assign a request", [
        "Open a new request and choose a collector. Collectors who cover the area are listed first.",
        "The time starts at what the household asked for. Change it only if you need to.",
        "Add a note for the collector, such as the gate number or floor.",
        "The collector gets an app notification and a WhatsApp message. The household gets the collector's name and an OTP once the collector acknowledges."]),
    ("When you can't take a request", [
        "Tap Deny and choose a reason. The central team is alerted and sends it to another partner.",
        "If a collector misses a visit, mark it missed and assign someone else the same day.",
        "Every request must be collected within 48 to 72 hours."]),
]


def ts(day: datetime, hour: float) -> datetime:
    return (day + timedelta(hours=hour)).replace(second=0, microsecond=0)


def seed(reset: bool = False):
    if reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    if db.scalar(select(Zone)):
        print("Database already has data. Use --reset to start again.")
        return
    now = S.now()

    zones = {}
    for no, code, name, lat, lng in ZONES:
        zones[no] = Zone(no=no, code=code, name=name, lat=lat, lng=lng)
        db.add(zones[no])
    mats = {}
    for code, name, paid, rate in MATERIALS:
        mats[code] = Material(code=code, name=name, paid=paid, rate_per_kg=rate)
        db.add(mats[code])
    db.flush()

    partners = {}
    for code, name, kind, phone, addr, zs, skip in PARTNERS:
        p = Partner(code=code, name=name, kind=kind, phone=phone, address=addr)
        p.zones = [zones[z] for z in zs]
        p.materials = [m for c, m in mats.items() if c != skip]
        partners[code] = p
        db.add(p)
    db.flush()

    admin = User(username="admin", password_hash=S.hash_password("admin123"), name="Asha (TSS Secretariat)", role="superadmin",
                 phone="+91 80000 00000", address="TSS office, Bengaluru")
    db.add(admin)
    coords = {
        "PT-01": User(username="naresh", password_hash=S.hash_password("123456"), name="Naresh", role="partner",
                      partner_id=partners["PT-01"].id, phone="+91 90000 00301", address="JP Nagar 3rd Phase"),
        "PT-02": User(username="priya", password_hash=S.hash_password("123456"), name="Priya", role="partner",
                      partner_id=partners["PT-02"].id, phone="+91 90000 00302", address="Domlur"),
        "PT-03": User(username="ravi", password_hash=S.hash_password("123456"), name="Ravi", role="partner",
                      partner_id=partners["PT-03"].id, phone="+91 90000 00303", address="Mahalakshmi Layout"),
    }
    db.add_all(coords.values())

    collectors = []
    for i, (code, name, addr, z, z2, pc) in enumerate(COLLECTORS):
        c = Collector(code=code, partner_id=partners[pc].id, name=name, phone=f"+91 90000 00{101 + i}", address=addr,
                      zone_id=zones[z].id, zone2_id=zones[z2].id if z2 else None, joined_on=date(2026, 6, 1) + timedelta(days=i * 3))
        collectors.append(c)
        db.add(c)
    db.flush()

    households = []
    for i, name in enumerate(HOUSEHOLDS):
        z = 4 if i < 3 else R.choice([1, 2, 3, 4, 4, 5])
        joined = now - timedelta(days=R.randint(25, 75), hours=R.randint(0, 12))
        h = Household(code=f"HH-{i + 1:04d}", phone=f"+91 98{450 + i:03d} {R.randint(10000, 99999)}", name=name,
                      language=R.choice(["English", "English", "Kannada", "Kannada", "Hindi", "Tamil"]),
                      age_band=R.choice(AGES), gender=R.choice(GENDERS),
                      address=f"{R.randint(2, 180)}, {R.choice(STREETS[z])}", zone_id=zones[z].id,
                      dwelling=R.choice(["Independent house", "Independent house", "Apartment"]),
                      consent_service_at=joined, consent_questions_at=joined if R.random() < 0.8 else None,
                      created_at=joined, last_seen_at=joined, chat_state="menu")
        households.append(h)
        db.add(h)
    # The first household is the one to try first in the WhatsApp simulator.
    households[0].age_band, households[0].gender, households[0].dwelling = "26–40", "Woman", "Independent house"
    households[0].consent_questions_at = now - timedelta(days=60)
    db.flush()

    def coll_for(zone_id, partner):
        cs = [c for c in collectors if c.partner_id == partner.id and zone_id in (c.zone_id, c.zone2_id)]
        return R.choice(cs or [c for c in collectors if c.partner_id == partner.id])

    def partner_for(zone_no, exclude=None):
        options = [p for p in partners.values() if zones[zone_no] in p.zones and p is not exclude]
        if not options:
            options = [p for p in partners.values() if p is not exclude]
        return options[0] if R.random() < 0.8 else R.choice(options)

    zone_no = {z.id: n for n, z in zones.items()}
    n_req = 0

    def make_request(h, created, materials, est):
        nonlocal n_req
        n_req += 1
        pref_day = (created + timedelta(days=R.choice([1, 1, 2]))).replace(hour=0, minute=0)
        r = Request(code=f"REQ-{4400 + n_req}", household_id=h.id, zone_id=h.zone_id, address=h.address, est_kg=est,
                    preferred_at=ts(pref_day, R.choice([10, 15])), has_photo=R.random() < 0.6, created_at=created)
        r.items = [RequestItem(material_id=m.id) for m in materials]
        db.add(r)
        db.flush()
        db.add(Message(household_id=h.id, direction="in", body="Hi", created_at=created - timedelta(minutes=6)))
        db.add(Message(household_id=h.id, direction="out", body=f"Thank you! Your request {r.code} is received.",
                       created_at=created))
        db.add(Event(request_id=r.id, at=created, actor=h.name, text="Requested a pickup on WhatsApp"))
        return r

    def do_route(r, p, at):
        db.add(Routing(request_id=r.id, partner_id=p.id, routed_by=admin.id, routed_at=at, response="pending"))
        r.partner_id, r.status, r.routed_at = p.id, "with_partner", at
        db.add(Event(request_id=r.id, at=at, actor=admin.name, text=f"Sent to partner {p.name}"))
        db.add(Notification(request_id=r.id, channel="app", recipient_type="partner", recipient=p.code,
                            body=f"New request {r.code}. Assign a collector or deny it.", created_at=at))
        db.flush()

    def do_assign(r, p, c, at, when):
        rt = db.scalar(select(Routing).where(Routing.request_id == r.id, Routing.response == "pending"))
        if rt:
            rt.response, rt.responded_at = "accepted", at
        u = coords[p.code]
        db.add(Assignment(request_id=r.id, collector_id=c.id, assigned_by=u.id, scheduled_at=when, created_at=at))
        r.collector_id, r.scheduled_at, r.status, r.assigned_at = c.id, when, "assigned", at
        h = db.get(Household, r.household_id)
        names = ", ".join(i.material.name for i in r.items) if all(i.material for i in r.items) else ""
        db.add(Event(request_id=r.id, at=at, actor=u.name, text=f"Assigned to {c.name} for {S.fmt_when(when)}"))
        db.add(Notification(request_id=r.id, channel="whatsapp", recipient_type="collector", recipient=c.phone, created_at=at,
                            body=f"PRIDE: {p.name} assigned you pickup {r.code} in {r.zone.name if r.zone else ''}, "
                                 f"{S.fmt_when(when)}. {names}, about {r.est_kg:g} kg. Open the app and tap \"I'll collect this\"."))
        wa = (f"Your pickup {r.code} is confirmed for {S.fmt_when(when)}.\nYour collector: {c.name} ({c.code}), "
              f"{p.name}.\nLook for the ID card and safety kit.")
        db.add(Notification(request_id=r.id, channel="whatsapp", recipient_type="household", recipient=h.phone, body=wa, created_at=at))
        db.add(Message(household_id=h.id, direction="out", body=wa, kind="template", created_at=at))

    # ---- 60 days of history
    for back in range(60, 0, -1):
        day = (now - timedelta(days=back)).replace(hour=0, minute=0, second=0)
        for _ in range(R.choice([1, 2, 2, 3, 3, 4])):
            h = R.choice(households)
            ms = R.sample(list(mats.values()), R.choice([1, 1, 2]))
            est = float(R.choice([6, 8, 10, 12, 15, 20, 25, 30]))
            created = ts(day, R.uniform(7, 21))
            if created > now - timedelta(days=3, hours=6):
                continue
            r = make_request(h, created, ms, est)
            db.flush()
            db.refresh(r)
            p = partner_for(zone_no[h.zone_id])
            t = created + timedelta(hours=R.uniform(0.3, 5))
            do_route(r, p, t)
            if R.random() < 0.08:  # first partner denies, central team sends it to another
                rt = db.scalar(select(Routing).where(Routing.request_id == r.id, Routing.response == "pending"))
                t += timedelta(hours=R.uniform(1, 4))
                rt.response, rt.reason, rt.responded_at = "denied", R.choice(["No collector free in time", "Quantity too small", "Outside our area"]), t
                db.add(Event(request_id=r.id, at=t, actor=coords[p.code].name, text=f"Denied by {p.name}: {rt.reason}"))
                db.add(Alert(kind="denied", request_id=r.id, partner_id=p.id, created_at=t, acknowledged_at=t + timedelta(hours=1),
                             message=f"{p.name} denied {r.code}: {rt.reason}"))
                p = partner_for(zone_no[h.zone_id], exclude=p)
                t += timedelta(hours=1)
                do_route(r, p, t)
            if R.random() < 0.03:
                r.status, r.cancel_reason = "cancelled", "Household cancelled"
                db.add(Event(request_id=r.id, at=t + timedelta(hours=2), actor=h.name, text="Cancelled: Household cancelled"))
                continue
            c = coll_for(h.zone_id, p)
            when = r.preferred_at if R.random() < 0.9 else r.preferred_at + timedelta(days=2)
            do_assign(r, p, c, t + timedelta(hours=R.uniform(0.5, 6)), when)
            got = round(max(1.5, est * R.uniform(0.7, 1.25)), 1)
            r.collected_at = when + timedelta(minutes=R.randint(-20, 90))
            r.total_kg, r.status = got, "collected"
            split = [got] if len(ms) == 1 else [round(got * 0.6, 1), round(got - round(got * 0.6, 1), 1)]
            r.weighed = [PickupItem(material_id=m.id, kg=k) for m, k in zip(ms, split)]
            db.add(Event(request_id=r.id, at=r.collected_at, actor=coords[p.code].name, text=f"Marked collected: {got:g} kg"))
            if R.random() < 0.78:
                pun = R.choice([5, 5, 5, 4, 4, 3]) if when == r.preferred_at else R.choice([2, 3, 3])
                beh = R.choice([5, 5, 5, 5, 4, 4, 3])
                db.add(Rating(request_id=r.id, collector_id=c.id, punctuality=pun, behaviour=beh,
                              created_at=r.collected_at + timedelta(hours=2)))
                r.status = "rated"
                db.add(Event(request_id=r.id, at=r.collected_at + timedelta(hours=2), actor=h.name,
                             text=f"Rated punctuality {pun}, behaviour {beh}"))
    db.flush()

    # ---- open work for the demo
    def recent(h, hours_ago, mat_codes, est):
        r = make_request(h, now - timedelta(hours=hours_ago), [mats[m] for m in mat_codes], est)
        db.flush()
        db.refresh(r)
        return r

    hh = {h.code: h for h in households}
    # Waiting for the central team to pick a partner
    recent(hh["HH-0004"], 1.5, ["metal"], 8)
    recent(hh["HH-0005"], 3, ["ewaste"], 6)
    recent(hh["HH-0009"], 5, ["paper", "plastic"], 15)
    # With partners, waiting for a collector
    for code, hrs, m, kg, pc in [("HH-0002", 6, ["clothes"], 10, "PT-01"), ("HH-0003", 9, ["paper"], 12, "PT-01"),
                                 ("HH-0011", 20, ["plastic"], 20, "PT-01"), ("HH-0013", 30, ["clothes", "glass"], 8, "PT-02"),
                                 ("HH-0017", 80, ["metal"], 10, "PT-02")]:
        r = recent(hh[code], hrs, m, kg)
        do_route(r, partners[pc], r.created_at + timedelta(hours=1))
    # Assigned, visit coming up
    for code, hrs, m, kg, pc in [("HH-0006", 26, ["plastic"], 25, "PT-01"), ("HH-0007", 30, ["clothes"], 8, "PT-01"),
                                 ("HH-0014", 40, ["paper"], 15, "PT-03")]:
        r = recent(hh[code], hrs, m, kg)
        p = partners[pc]
        do_route(r, p, r.created_at + timedelta(hours=1))
        when = (now + timedelta(days=1)).replace(hour=R.choice([10, 15]), minute=0, second=0)
        r.preferred_at = when
        do_assign(r, p, coll_for(r.zone_id, p), r.created_at + timedelta(hours=3), when)
    db.flush()

    # ---- questionnaires
    fest = {
        "Diwali": Festival(name="Diwali", starts_on=date(2026, 11, 1), ends_on=date(2026, 11, 12)),
        "Christmas": Festival(name="Christmas", starts_on=date(2026, 12, 18), ends_on=date(2026, 12, 26)),
        "Sankranti": Festival(name="Sankranti", starts_on=date(2027, 1, 10), ends_on=date(2027, 1, 16)),
        "Holi": Festival(name="Holi", starts_on=date(2027, 3, 18), ends_on=date(2027, 3, 23)),
    }
    db.add_all(fest.values())
    qs = []
    for text, opts, trait in QUESTIONS:
        q = Question(text=text, options=json.dumps(opts), trait=trait)
        qs.append(q)
        db.add(q)
    db.flush()

    def make_set(name, qids, status="draft", **kw):
        s = QuestionSet(name=name, status=status, created_at=now - timedelta(days=40), **kw)
        s.questions = [SetQuestion(question_id=qs[i].id, position=n) for n, i in enumerate(qids)]
        db.add(s)
        return s

    s_intro = make_set("Getting to know you", [0, 2, 6], status="active", gap_days=14)
    s_older = make_set("Easier ways to reach us", [3], status="active", age_bands="60+", gap_days=14)
    make_set("Diwali clear-out", [1, 5], festival_id=fest["Diwali"].id, gap_days=14)
    make_set("Clothes follow-up", [4], needs_question_id=None, gap_days=14)
    make_set("Summer clear-out", [1], season="Summer", gap_days=21)
    db.flush()
    follow = db.scalar(select(QuestionSet).where(QuestionSet.name == "Clothes follow-up"))
    follow.needs_question_id, follow.needs_answer = qs[0].id, "Give to domestic help"

    # Past sends with answers, so personas already have something in them.
    for h in households:
        if not h.consent_questions_at or R.random() < 0.3:
            continue
        sent = now - timedelta(days=R.randint(18, 35))
        snd = Send(set_id=s_intro.id, household_id=h.id, sent_at=sent, status="completed", position=3)
        db.add(snd)
        db.flush()
        for i in (0, 2, 6):
            q = qs[i]
            ans = json.loads(q.options)[0] if h is households[0] and i == 0 else R.choice(json.loads(q.options))
            db.add(Answer(send_id=snd.id, household_id=h.id, question_id=q.id, answer=ans, answered_at=sent + timedelta(minutes=5)))
            db.add(PersonaTrait(household_id=h.id, trait=q.trait, value=ans, source="Getting to know you", updated_at=sent))
        if h.age_band == "60+":
            s2 = now - timedelta(days=R.randint(1, 3))
            snd2 = Send(set_id=s_older.id, household_id=h.id, sent_at=s2, status="completed", position=1)
            db.add(snd2)
            db.flush()
            ans = R.choice(json.loads(qs[3].options))
            db.add(Answer(send_id=snd2.id, household_id=h.id, question_id=qs[3].id, answer=ans, answered_at=s2))
            db.add(PersonaTrait(household_id=h.id, trait=qs[3].trait, value=ans, source="Easier ways to reach us", updated_at=s2))

    for title, points in HELP:
        db.add(HelpArticle(title=title, points=json.dumps(points)))

    S.fill_coordinates(db)
    db.commit()
    from .upgrade import add_roles, add_samples
    add_samples(db)
    add_roles(db)
    print(f"Seeded {len(households)} households, {n_req} requests, {len(collectors)} collectors, {len(partners)} partners.")


if __name__ == "__main__":
    seed(reset="--reset" in sys.argv)
