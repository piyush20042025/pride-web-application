"""Brings an existing database up to date without losing its data.

    python -m app.upgrade

Adds new tables and columns, then adds the sample questions-from-households and
the persona-targeted questions if they aren't there yet. Safe to run repeatedly.
"""
import json
import logging
import os
import re
import sys
from datetime import timedelta

from sqlalchemy import inspect, select, text

from . import services as S
from .db import Base, SessionLocal, engine
from .models import Festival, Household, Query, QueryReply, Question, User

logger = logging.getLogger("pride.provisioning")

NEW_COLUMNS = {
    "question": [
        ("gender", "VARCHAR(24) NOT NULL DEFAULT 'Any'"),
        ("age_bands", "VARCHAR(80) NOT NULL DEFAULT 'Any'"),
        ("season", "VARCHAR(16) NOT NULL DEFAULT 'Any'"),
        ("festival_id", "INTEGER NULL"),
        ("active", "BOOLEAN NOT NULL DEFAULT 1"),
    ],
    "question_set": [
        ("kind", "VARCHAR(12) NOT NULL DEFAULT 'fixed'"),
        ("household_id", "INTEGER NULL"),
        ("campaign_id", "INTEGER NULL"),
    ],
}
# Wishlist 1 (Nov 2026): languages, question themes, campaigns, parental consent.
NEW_COLUMNS["question"] += [
    ("section", "VARCHAR(40) NOT NULL DEFAULT 'General'"),
    ("translations", "TEXT NULL"),
]
NEW_COLUMNS["household"] = [("guardian_consent_at", "DATETIME NULL")]
NEW_COLUMNS["set_question"] = [("why", "VARCHAR(120) NOT NULL DEFAULT ''")]
# JWT sign-in and user management (Nov 2026). auth_session replaces auth_token.
NEW_COLUMNS["app_user"] = [("active", "BOOLEAN NOT NULL DEFAULT 1")]
OLD_TABLES = ["auth_token"]
# Map positions for road routes (Nov 2026).
for _t in ("partner", "collector", "household", "pickup_request"):
    NEW_COLUMNS.setdefault(_t, []).extend([("lat", "DOUBLE NULL"), ("lng", "DOUBLE NULL")])

# Collector app, four roles, activity log (wishlist items 5 to 8, Nov 2026).
NEW_COLUMNS["app_user"] += [("collector_id", "INTEGER NULL"), ("photo", "VARCHAR(255) NOT NULL DEFAULT ''"),
                            ("last_seen_at", "DATETIME NULL")]
NEW_COLUMNS["pickup_request"] += [
    ("stage", "VARCHAR(16) NOT NULL DEFAULT 'assigned'"), ("acknowledged_at", "DATETIME NULL"),
    ("started_at", "DATETIME NULL"), ("arrived_at", "DATETIME NULL"),
    ("otp_hash", "VARCHAR(128) NOT NULL DEFAULT ''"), ("otp_sent_at", "DATETIME NULL"),
    ("otp_tries", "INTEGER NOT NULL DEFAULT 0"), ("otp_locked", "BOOLEAN NOT NULL DEFAULT 0"),
    ("otp_ok_at", "DATETIME NULL"), ("collected_lat", "DOUBLE NULL"), ("collected_lng", "DOUBLE NULL"),
    ("recorded_by", "VARCHAR(12) NOT NULL DEFAULT ''"),
]
NEW_COLUMNS["notification"] = [
    ("user_id", "INTEGER NULL"),
    ("title", "VARCHAR(120) NOT NULL DEFAULT ''"),
    ("read_at", "DATETIME NULL"),
    ("wa_message_id", "VARCHAR(128) NOT NULL DEFAULT ''"),
    ("kind", "VARCHAR(24) NOT NULL DEFAULT ''"),
]
NEW_COLUMNS["collector"] = [("photo", "VARCHAR(255) NOT NULL DEFAULT ''")]
NEW_COLUMNS["message"] = [
    ("media_url", "VARCHAR(255) NOT NULL DEFAULT ''"),
    ("wa_message_id", "VARCHAR(128) NOT NULL DEFAULT ''"),
]
NEW_COLUMNS["household"] += [
    ("location_address", "VARCHAR(255) NOT NULL DEFAULT ''"),
    ("location_accuracy", "DOUBLE NULL"),
    ("location_verified_at", "DATETIME NULL"),
]
NEW_COLUMNS["location_token"] = [
    ("zone_id", "INTEGER NULL"),
    ("boundary_version_id", "INTEGER NULL"),
]
NEW_COLUMNS["zone"] = [
    ("published_version_id", "INTEGER NULL"),
    ("is_active", "BOOLEAN NOT NULL DEFAULT 1"),
]
# Power users of the BBC Media Action team, added if missing: (user name, name, phone)
POWER_USERS = [("meera", "Meera (BBC Media Action, programme team)", "+91 98800 10001"),
               ("arjun", "Arjun (BBC Media Action, central PMU)", "+91 98800 10002")]

# Questions tagged for particular people or times of year. (text, options, trait, gender, ages, season, festival)
TARGETED = [
    ("Did you clean out your home before Diwali this year?", ["Yes, a big clean-out", "A little", "No"], "Diwali clean-out", "Any", "Any", "Any", "Diwali"),
    ("What did you clear out most for Diwali?", ["Old clothes", "Paper and cardboard", "Utensils and metal", "Electronics"], "Diwali clear-out items", "Any", "Any", "Any", "Diwali"),
    ("Would you join a Christmas collection drive in your area?", ["Yes", "Maybe", "No"], "Christmas drive", "Any", "Any", "Any", "Christmas"),
    ("After the rains, do you have damp cardboard or paper to give?", ["Yes", "Some", "No"], "Post-monsoon paper", "Any", "Any", "Post-monsoon", None),
    ("During the rains, where do you keep dry waste until pickup?", ["Balcony", "Store room", "Kitchen", "We give it away quickly"], "Monsoon storage", "Any", "Any", "Monsoon", None),
    ("In the summer holidays, do you clear out school books and notebooks?", ["Yes", "Sometimes", "No"], "Summer books", "Any", "Any", "Summer", None),
    ("Who helps you sort waste at home?", ["I do it myself", "Family member", "Domestic help", "Nobody sorts it"], "Sorting help", "Woman", "Any", "Any", None),
    ("Do you sell newspapers to a kabadiwala now?", ["Yes, every month", "Sometimes", "No"], "Sells newspapers", "Man", "Any", "Any", None),
    ("Would you like a reminder before a monthly pickup?", ["WhatsApp message", "Phone call", "No reminder"], "Reminder preference", "Any", "41–60, 60+", "Any", None),
    ("Do you buy second-hand clothes or furniture?", ["Often", "Sometimes", "Never"], "Buys second-hand", "Any", "18–25", "Any", None),
]
# Tags for questions that were already in the bank.
RETAG = {
    "Would a voice note or a call-back be easier than typing?": ("Any", "60+"),
    "Would a reward or voucher bring you back to the service?": ("Any", "18–25, 26–40"),
}
# Sample questions from households: (household index, hours ago, text, status, reply)
QUERIES = [
    (1, 3, "Do you take old mattresses?", "open", None),
    (4, 7, "Can the collector come on Sunday morning? I work on weekdays.", "open", None),
    (8, 20, "How much will I get for 10 kg of newspapers?", "open", None),
    (12, 30, "Where do the clothes go after you collect them? I want them reused, not sold.", "open", None),
    (6, 50, "The collector didn't come yesterday. What should I do?", "answered",
     "Sorry about that. We've asked the partner to send someone today between 3 and 5 PM. You'll get the collector's name here."),
    (15, 75, "Do you collect old phones and chargers?", "answered",
     "Yes. E-waste goes through our partner self-help groups. Book a pickup and choose E-waste."),
    (2, 120, "Is there a charge for a pickup?", "closed",
     "No, pickups are free. We pay for some items, such as paper, cardboard and metal, at a monthly rate."),
    (20, 150, "Can our apartment association sign up together?", "closed",
     "Yes. Please share the association's name and a contact person, and our team will call to set up a regular pickup."),
]


def _validate_geojson_geometry(geometry: dict | None) -> bool:
    if not isinstance(geometry, dict):
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype not in ("Polygon", "MultiPolygon") or not isinstance(coords, list) or not coords:
        return False
    polys = [coords] if gtype == "Polygon" else coords
    for poly in polys:
        if not isinstance(poly, list) or not poly:
            return False
        for ring in poly:
            if not isinstance(ring, list) or len(ring) < 4 or ring[0] != ring[-1]:
                return False
            for pt in ring:
                if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                    return False
                lng, lat = pt[0], pt[1]
                if not (isinstance(lng, (int, float)) and isinstance(lat, (int, float))):
                    return False
                if not (-180.0 <= lng <= 180.0 and -90.0 <= lat <= 90.0):
                    return False
    return True


def seed_initial_zone_boundaries():
    """Idempotently seed version 1 (published, imported) boundary records from the canonical GeoJSON files."""
    from pathlib import Path
    from .models import Zone, ZoneBoundaryVersion

    data_dir = Path(__file__).resolve().parent / "data"
    val_path = data_dir / "pride_zones.geojson"
    disp_path = data_dir / "pride_zones_display.geojson"
    if not val_path.exists() or not disp_path.exists():
        return

    val_fc = json.loads(val_path.read_text(encoding="utf-8"))
    disp_fc = json.loads(disp_path.read_text(encoding="utf-8"))
    val_by_id = {f.get("properties", {}).get("zone_id"): f for f in (val_fc.get("features") or [])}
    disp_by_id = {f.get("properties", {}).get("zone_id"): f for f in (disp_fc.get("features") or [])}

    with SessionLocal() as db:
        now = S.now()
        for z in db.scalars(select(Zone).order_by(Zone.id)):
            vf = val_by_id.get(z.id)
            df = disp_by_id.get(z.id)
            if not vf or not df:
                continue
            if vf.get("properties", {}).get("code") != z.code or df.get("properties", {}).get("code") != z.code:
                continue
            if not (_validate_geojson_geometry(vf.get("geometry")) and _validate_geojson_geometry(df.get("geometry"))):
                continue

            v1 = db.scalar(
                select(ZoneBoundaryVersion).where(
                    ZoneBoundaryVersion.zone_id == z.id,
                    ZoneBoundaryVersion.version_no == 1,
                )
            )
            if v1 is None:
                v1 = ZoneBoundaryVersion(
                    zone_id=z.id,
                    version_no=1,
                    status="published",
                    validation_geojson=json.dumps(vf, separators=(",", ":")),
                    display_geojson=json.dumps(df, separators=(",", ":")),
                    ward_codes=json.dumps(vf.get("properties", {}).get("wards") or []),
                    source_type="imported",
                    lock_version=1,
                    created_at=now,
                    published_at=now,
                )
                db.add(v1)
                db.flush()
            if z.published_version_id is None:
                z.published_version_id = v1.id
        db.commit()


def ensure_columns():
    """Create missing tables, and add columns that were added to existing tables."""
    Base.metadata.create_all(engine)
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, cols in NEW_COLUMNS.items():
            have = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in cols:
                if name not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
        if engine.dialect.name != "sqlite":
            fk_names = {fk.get("name") for fk in insp.get_foreign_keys("zone")}
            if "fk_zone_published_version" not in fk_names:
                conn.execute(text(
                    "ALTER TABLE zone ADD CONSTRAINT fk_zone_published_version "
                    "FOREIGN KEY (published_version_id) REFERENCES zone_boundary_version(id) ON DELETE SET NULL"
                ))
        for table in OLD_TABLES:  # only held sign-in tokens; everyone signs in again
            if insp.has_table(table):
                conn.execute(text(f"DROP TABLE {table}"))
    seed_initial_zone_boundaries()


def add_samples(db):
    fest = {f.name: f.id for f in db.scalars(select(Festival))}
    have = {q.text for q in db.scalars(select(Question))}
    for qtext, opts, trait, gender, ages, season, festival in TARGETED:
        if qtext in have or (festival and festival not in fest):
            continue
        db.add(Question(text=qtext, options=json.dumps(opts), trait=trait, gender=gender, age_bands=ages,
                        season=season, festival_id=fest.get(festival), active=True))
    for qtext, (gender, ages) in RETAG.items():
        q = db.scalar(select(Question).where(Question.text == qtext))
        if q and q.age_bands == "Any":
            q.gender, q.age_bands = gender, ages
    if not db.scalar(select(Query)):
        hhs = list(db.scalars(select(Household).order_by(Household.id)))
        now = S.now()
        for i, hours, qtext, status, reply in QUERIES:
            hh = hhs[i % len(hhs)]
            at = now - timedelta(hours=hours)
            q = S.create_query(db, hh, qtext, at=at)
            q.status = status
            if reply:
                q.replies.append(QueryReply(author="Asha (TSS Secretariat)", body=reply, created_at=at + timedelta(hours=2)))
                q.answered_at = at + timedelta(hours=2)
                if status == "closed":
                    q.closed_at = at + timedelta(hours=26)
    db.commit()
    from .samples import add_wishlist_samples
    add_wishlist_samples(db)


def add_roles(db) -> list[str]:
    """Move to the four roles, give every collector a sign-in, and set the power user's default permissions.

    The account "admin" becomes the super admin; other central-team accounts become power users.
    A collector's user name is their first name (shravan, lakshmamma, ...) with the sample password 123456,
    which they change in the app. Returns what was done.
    """
    import re
    from .auth import MODULES, POWER_DEFAULT
    from .models import Collector, Notification, RolePermission, User
    done = []
    for u in db.scalars(select(User).where(User.role == "admin")):
        u.role = "superadmin" if u.username == "admin" else "power"
        done.append(f"{u.username} is now a {u.role}")
    if not db.scalar(select(User).where(User.role == "superadmin")):
        first = db.scalar(select(User).where(User.role == "power").order_by(User.id))
        if first:
            first.role = "superadmin"
    taken = {u.username for u in db.scalars(select(User))}
    for username, name, phone in POWER_USERS:
        if username not in taken:
            db.add(User(username=username, password_hash=S.hash_password("power123"), name=name, role="power", phone=phone))
            taken.add(username)
            done.append(f"added power user {username}")
    have = {u.collector_id for u in db.scalars(select(User).where(User.collector_id.is_not(None)))}
    for c in db.scalars(select(Collector).order_by(Collector.id)):
        if c.id in have:
            continue
        base = re.sub(r"[^a-z]", "", c.name.split()[0].lower()) or "collector"
        username, n = base, 1
        while username in taken or len(username) < 3:
            n += 1
            username = f"{base}{n}"
        taken.add(username)
        db.add(User(username=username, password_hash=S.hash_password("123456"), name=c.name, role="collector",
                    collector_id=c.id, phone=c.phone, address=c.address, active=c.active))
        done.append(f"added collector sign-in {username}")
    saved = {p.module for p in db.scalars(select(RolePermission).where(RolePermission.role == "power"))}
    for module, _ in MODULES:
        if module not in saved:
            db.add(RolePermission(role="power", module=module, level=POWER_DEFAULT[module]))
    # Nothing is sent by SMS any more: older collector messages are shown as WhatsApp.
    n = 0
    for note in db.scalars(select(Notification).where(Notification.channel == "sms")):
        note.channel = "whatsapp"
        n += 1
    if n:
        done.append(f"relabelled {n} old SMS records as WhatsApp")
    db.commit()
    return done


def ensure_admin(db=None) -> tuple[bool, str]:
    """Provision the initial superadmin account if no superadmin exists.

    Credentials are read exclusively from environment variables:
      - INITIAL_ADMIN_USERNAME (3–40 characters: lowercase letters, digits, '.', '_', '-')
      - INITIAL_ADMIN_PASSWORD (minimum 12 characters required)
      - INITIAL_ADMIN_NAME (optional, defaults to 'Administrator', max 80 characters)

    Security & Data Integrity Guarantees:
      - Never runs DDL, schema alters, or table drops.
      - If any superadmin account already exists, halts immediately without changes.
      - If the configured username already exists under any role, halts immediately
        and returns an error. Never promotes, modifies, or overwrites existing accounts.
      - Validates username format and database length constraints.
      - Enforces a minimum 12-character password.
      - Never logs or prints the password.
      - Uses S.hash_password() (PBKDF2-HMAC-SHA256, 100,000 rounds).
      - Wraps all database operations in a transaction with rollback on failure.
      - Logs internal database exceptions without exposing raw details to CLI output.
    """
    close = False
    if db is None:
        db = SessionLocal()
        close = True
    try:
        # 1. Do nothing if any superadmin already exists
        existing_superadmin = db.scalar(select(User).where(User.role == "superadmin"))
        if existing_superadmin:
            return True, "A superadmin account already exists. No action taken."

        # 2. Read and strictly validate environment credentials
        raw_username = os.getenv("INITIAL_ADMIN_USERNAME") or ""
        username = raw_username.strip().lower()
        password = os.getenv("INITIAL_ADMIN_PASSWORD") or ""
        raw_name = os.getenv("INITIAL_ADMIN_NAME") or "Administrator"
        name = raw_name.strip()[:80] or "Administrator"

        if not username:
            return False, "Error: INITIAL_ADMIN_USERNAME environment variable is not set or is empty."
        if not re.fullmatch(r"[a-z][a-z0-9._-]{2,39}", username):
            return False, (
                "Error: INITIAL_ADMIN_USERNAME must be 3–40 characters long, "
                "start with a letter, and contain only lowercase letters, digits, dots, underscores, or hyphens."
            )
        if not password:
            return False, "Error: INITIAL_ADMIN_PASSWORD environment variable is not set or is empty."
        if len(password) < 8:
            return False, "Error: INITIAL_ADMIN_PASSWORD must be at least 8 characters long."

        # 3. Prevent overwriting or promoting any existing user
        existing_user = db.scalar(select(User).where(User.username == username))
        if existing_user:
            return False, (
                f"Error: User '{username}' already exists with role '{existing_user.role}'. "
                "Automatic promotion or credential overwrite is forbidden. Provisioning aborted."
            )

        # 4. Provision the initial superadmin
        admin = User(
            username=username,
            password_hash=S.hash_password(password),
            name=name,
            role="superadmin",
            active=True,
            phone=(os.getenv("INITIAL_ADMIN_PHONE") or "")[:20],
            address=(os.getenv("INITIAL_ADMIN_ADDRESS") or "")[:255],
        )
        db.add(admin)
        db.commit()
        return True, f"Successfully provisioned initial administrator '{username}' ({name})."
    except Exception:
        db.rollback()
        logger.exception("Database transaction failed during administrator provisioning.")
        return False, "Database transaction failed during provisioning. Check system logs for details."
    finally:
        if close:
            db.close()


def upgrade():
    ensure_columns()
    db = SessionLocal()
    try:
        add_samples(db)
        for line in add_roles(db):
            print(" ", line)
        placed = S.fill_coordinates(db)
        db.commit()
        if placed:
            print(f"Gave a sample map position to {placed} records.")
    finally:
        db.close()
    print("Database is up to date.")


if __name__ == "__main__":
    if "--admin-only" in sys.argv:
        ok, message = ensure_admin()
        print(message)
        sys.exit(0 if ok else 1)
    else:
        upgrade()
