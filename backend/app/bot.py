"""WhatsApp chatbot for households, in English, Hindi, Kannada and Tamil.

Fixed menus, plus FAQ answers standing in for the AI. All wording is in i18n.py.
"""
import json
import os
import unicodedata
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import i18n as I
from . import location_api
from . import services as S
from . import wa_gateway
from .models import Event, Household, Material, Message, Request, RequestItem, RequestPhoto, Send, Zone

LANGS = I.LANGS
AGES = I.OPTIONS["ages"]["English"]
GENDERS = I.OPTIONS["genders"]["English"]
QTY = dict(zip(I.OPTIONS["qty"]["English"], [3.0, 8.0, 15.0, 30.0]))
MIN_KG = 5.0  # below this a doorstep pickup doesn't cover its cost
SLOTS = [(10, 12), (15, 17)]  # pickup windows, start and end hour
DATE_MAX_DAYS = 14  # a household can book from tomorrow up to this many days ahead
DATE_LIST_DAYS = 9  # days shown as a list when the calendar is unavailable (WhatsApp lists hold 10 rows)

# (English keywords, answer key). Free text in other languages that matches nothing goes to the team.
FAQ = [
    (("not collect", "don't collect", "dont collect", "footwear", "shoes", "undergarment"), "faq_not_collect"),
    (("recycle", "where does", "happen to"), "faq_recycled"),
    (("pay", "price", "rate", "money", "rupee"), "faq_payment"),
    (("time", "how long", "when"), "faq_time"),
]


def say(db, hh, key, options_key=None, **kw):
    if options_key == "menu":
        button = I.t(hh.language, "menu_button")
    elif options_key:
        button = I.t(hh.language, "choose_button")
    else:
        button = None
    S.bot_say(db, hh, I.t(hh.language, key, **kw), I.opts(hh.language, options_key) if options_key else None,
              list_button=button)


def handle(db: Session, hh: Household, text: str, kind: str = "text", *,
           photo_id: int | None = None, media_url: str = "", wa_message_id: str = "", photo_failed: bool = False,
           flow_json: dict | None = None, flow_meta: dict | None = None):
    """Process one incoming message and write the replies. The caller commits."""
    text = (text or "").strip()
    if kind not in ("text", "photo"):
        kind = "text"
    db.add(Message(household_id=hh.id, direction="in", body=text if kind == "text" else "Photo",
                   kind=kind, media_url=media_url, wa_message_id=wa_message_id, options="[]", created_at=S.now()))
    idle = hh.last_seen_at and S.now() - hh.last_seen_at > timedelta(minutes=60)
    hh.last_seen_at = S.now()
    data = json.loads(hh.chat_data or "{}")
    state = hh.chat_state or "start"
    low = text.lower()

    if low == "stop":
        hh.questions_opted_out = True
        return say(db, hh, "stop_done")
    if state.startswith("p_") and idle:
        say(db, hh, "welcome_back_restart")
        return menu(db, hh)
    if low in ("otp", "my otp", "send otp", "send my otp again", "resend otp") and hh.consent_service_at \
            and state not in ("questions", "language", "change_language"):
        return otp_again(db, hh)
    if (low in ("0", "menu", "hi", "hello") or (not text.isdigit() and I.choose(text, "faq_more", hh.language) == "Menu")) \
            and hh.consent_service_at and state not in ("questions", "language", "change_language"):
        return menu(db, hh, greet=low in ("hi", "hello"), keep_pending=True)

    if state not in ("start", "language", "change_language") and is_change_language(text):
        if state == "menu" and data.get("pending_reg") in REG_STAGES:
            data["resume_state"] = data["pending_reg"]
        elif state == "menu" and data.get("pending_stage"):
            data["resume_state"] = data["pending_stage"]
        else:
            data["resume_state"] = state
        save(hh, "change_language", data)
        return ask_language(db, hh, "change_language")

    # Allow attaching additional waste photos during an active booking before confirmation
    if kind == "photo" and photo_id is not None and state in ("p_location", "p_address", "p_address_text", "p_zone", "p_date", "p_time", "p_confirm"):
        ids = list(data.get("photo_ids") or [])
        if photo_id not in ids:
            ids.append(photo_id)
        data["photo_ids"] = ids
        data["photo"] = True
        save(hh, state, data)
        if state == "p_confirm":
            return show_summary(db, hh, data)
        return say(db, hh, "photo_added")

    if state == "p_photo":
        return p_photo(db, hh, text, data, kind, photo_id=photo_id, photo_failed=photo_failed)

    # Allow attaching a waste photo after a pickup request has already been created
    if kind == "photo" and photo_id is not None and not state.startswith("p_"):
        open_req = db.scalar(
            select(Request)
            .where(Request.household_id == hh.id, Request.status.in_(("new", "with_partner", "assigned")))
            .order_by(Request.id.desc())
        )
        rp = db.get(RequestPhoto, photo_id)
        if open_req and rp and rp.household_id == hh.id and rp.request_id is None:
            rp.request_id = open_req.id
            open_req.has_photo = True
            S.log(db, open_req, hh.name or hh.phone, "Sent a waste photo on WhatsApp", kind="Request", who="household")
            return say(db, hh, "photo_added")

    if state == "p_materials":
        return p_materials(db, hh, text, data, kind, flow_json=flow_json)
    if state == "p_date":
        return p_date(db, hh, text, data, kind, flow_json=flow_json)

    step = STEPS.get(state, start)
    step(db, hh, text, data, kind)


def save(hh: Household, state: str, data: dict | None = None):
    hh.chat_state = state
    if data is not None:
        hh.chat_data = json.dumps(data)


def first_name(hh):
    return (" " + hh.name.split()[0]) if hh.name else ""


REG_STAGES = ("consent", "name", "age", "gender", "q_consent", "guardian")


def menu(db: Session, hh: Household, greet: bool = False, keep_pending: bool = False):
    cur_state = hh.chat_state or "start"
    cur_data = json.loads(hh.chat_data or "{}")
    new_data: dict = {}
    if keep_pending:
        pending = cur_state if cur_state in REG_STAGES else cur_data.get("pending_reg")
        if pending in REG_STAGES:
            new_data["pending_reg"] = pending
        elif cur_state == "p_location" or cur_data.get("pending_stage") == "p_location":
            new_data = dict(cur_data)
            new_data["pending_stage"] = "p_location"
    if greet:
        say(db, hh, "hello_back", name=first_name(hh))
    say(db, hh, "menu_ask", "menu")
    save(hh, "menu", new_data)
    queued = db.scalar(select(Send).where(Send.household_id == hh.id, Send.status == "queued").order_by(Send.id))
    if queued:
        S.start_questions(db, hh, queued)


def is_change_language(text: str) -> bool:
    t = " ".join((text or "").strip().split()).lower()
    if not t:
        return False
    labels = {I.OPTIONS["menu"][lang][6].lower() for lang in LANGS}
    return t in labels or t == "change language"


def resume_stage(db, hh, prev_state: str, data: dict):
    """Resume the exact interrupted stage in hh.language after changing language."""
    if prev_state == "consent":
        say(db, hh, "consent_ask", "consent")
        return save(hh, "consent", data)
    if prev_state == "name":
        say(db, hh, "name_ask")
        return save(hh, "name", data)
    if prev_state == "age":
        say(db, hh, "age_ask", "ages")
        return save(hh, "age", data)
    if prev_state == "gender":
        say(db, hh, "gender_ask", "genders")
        return save(hh, "gender", data)
    if prev_state == "q_consent":
        say(db, hh, "q_consent_ask", "yesno")
        return save(hh, "q_consent", data)
    if prev_state == "guardian":
        say(db, hh, "guardian_ask", "yesno")
        return save(hh, "guardian", data)
    if prev_state == "p_materials":
        mats = list(db.scalars(select(Material).order_by(Material.id)))
        S.bot_say(db, hh, I.t(hh.language, "mat_ask"), [I.material(hh.language, m.name) for m in mats],
                  flow=material_flow_for(hh.language, mats))
        return save(hh, "p_materials", data)
    if prev_state == "p_qty" and data.get("queue"):
        return next_qty(db, hh, data)
    if prev_state == "p_drive":
        say(db, hh, "too_little", "yesno")
        return save(hh, "p_drive", data)
    if prev_state == "p_photo":
        say(db, hh, "photo_ask")
        return save(hh, "p_photo", data)
    if prev_state == "p_location":
        if has_verified_location(hh) and not data.get("location_updated"):
            say(db, hh, "location_saved_addr", "saved_location")
            return save(hh, "p_location", data)
        return send_location_link(db, hh, data, zone_id=data.get("zone_id"))
    if prev_state == "p_address":
        return ask_address(db, hh, data)
    if prev_state == "p_address_text":
        say(db, hh, "addr_ask")
        return save(hh, "p_address_text", data)
    if prev_state == "p_zone":
        zones = list(db.scalars(select(Zone).order_by(Zone.no)))
        S.bot_say(db, hh, I.t(hh.language, "area_ask"), [z.name for z in zones])
        return save(hh, "p_zone", data)
    if prev_state == "p_date":
        return ask_date(db, hh, data)
    if prev_state == "p_time" and data.get("date"):
        return ask_time(db, hh, data)
    if prev_state == "p_confirm" and data.get("slot"):
        return show_summary(db, hh, data)
    return menu(db, hh)


def ask_language(db, hh, state="language"):
    S.bot_say(db, hh, I.t("English", "lang_ask"), [I.LANG_LABELS[x] for x in LANGS],
              list_button=I.t(hh.language, "choose_button"))
    save(hh, state)


LANG_ALIASES = {
    "english": "English", "en": "English", "eng": "English",
    "hindi": "Hindi", "hi": "Hindi", "hin": "Hindi", "हिंदी": "Hindi", "हिन्दी": "Hindi",
    "kannada": "Kannada", "kn": "Kannada", "kan": "Kannada", "ಕನ್ನಡ": "Kannada",
    "tamil": "Tamil", "ta": "Tamil", "tam": "Tamil", "தமிழ்": "Tamil",
}


def pick_language(text):
    norm = unicodedata.normalize("NFC", " ".join((text or "").strip().split())).lower()
    if norm in LANG_ALIASES:
        return LANG_ALIASES[norm]
    return I.choose(text, (LANGS, [I.LANG_LABELS[x] for x in LANGS]), None)


def start(db, hh, text, data, kind):
    if hh.consent_service_at:
        say(db, hh, "welcome")
        return menu(db, hh)
    ask_language(db, hh)


def language(db, hh, text, data, kind):
    c = pick_language(text)
    if not c:
        return ask_language(db, hh)
    hh.language = c
    say(db, hh, "welcome")
    say(db, hh, "consent_ask", "consent")
    save(hh, "consent")


def change_language(db, hh, text, data, kind):
    c = pick_language(text)
    if not c:
        return ask_language(db, hh, "change_language")
    hh.language = c
    say(db, hh, "lang_changed")
    pending = data.pop("pending_reg", None)
    pending_stage = data.pop("pending_stage", None)
    prev = data.pop("resume_state", None) or (pending if pending in REG_STAGES else pending_stage or "menu")
    resume_stage(db, hh, prev, data)


def consent(db, hh, text, data, kind):
    c = I.choose(text, "consent", hh.language)
    if c == "I agree":
        hh.consent_service_at = S.now()
        say(db, hh, "name_ask")
        return save(hh, "name")
    if c == "No thanks":
        say(db, hh, "consent_no")
        return save(hh, "start")
    say(db, hh, "tap_choice", "consent")


def name(db, hh, text, data, kind):
    if len(text) < 2:
        return say(db, hh, "name_retry")
    # Keep the name as typed; only fix all-lower or all-upper names.
    hh.name = text.title() if text.islower() or text.isupper() else text
    say(db, hh, "age_ask", "ages")
    save(hh, "age")


def age(db, hh, text, data, kind):
    c = I.choose(text, "ages", hh.language) or I.choose((text or "").replace("-", "–"), "ages", hh.language)
    if not c:
        return say(db, hh, "tap_choice", "ages")
    hh.age_band = "" if c == "Prefer not to say" else c
    say(db, hh, "gender_ask", "genders")
    save(hh, "gender")


def gender(db, hh, text, data, kind):
    c = I.choose(text, "genders", hh.language)
    if not c:
        return say(db, hh, "tap_choice", "genders")
    hh.gender = "" if c == "Prefer not to say" else c
    say(db, hh, "q_consent_ask", "yesno")
    save(hh, "q_consent")


def q_consent(db, hh, text, data, kind):
    c = I.choose(text, "yesno", hh.language)
    if not c:
        return say(db, hh, "tap_choice", "yesno")
    if c == "Yes":
        if hh.age_band == "Under 18":
            # India's DPDP Act needs a parent's or guardian's consent for a child's data.
            say(db, hh, "guardian_ask", "yesno")
            return save(hh, "guardian")
        hh.consent_questions_at = S.now()
    say(db, hh, "all_set")
    menu(db, hh)


def guardian(db, hh, text, data, kind):
    c = I.choose(text, "yesno", hh.language)
    if not c:
        return say(db, hh, "tap_choice", "yesno")
    if c == "Yes":
        hh.consent_questions_at = S.now()
        hh.guardian_consent_at = S.now()
    say(db, hh, "all_set")
    menu(db, hh)


def menu_choice(db, hh, text, data, kind):
    c = I.choose(text, "menu", hh.language) or I.choose(text, "faq_more", hh.language) or menu_prefix(text, hh.language)
    if not c and (text.isdigit() or len(text) < 4 or kind != "text" or is_button_word(text)):
        return say(db, hh, "tap_choice", "menu")
    if c == "Request a pickup":
        mats = list(db.scalars(select(Material).order_by(Material.id)))
        S.bot_say(db, hh, I.t(hh.language, "mat_ask"), [I.material(hh.language, m.name) for m in mats],
                  flow=material_flow_for(hh.language, mats))
        return save(hh, "p_materials", {"materials": []})
    if c == "Track my request":
        r = db.scalar(select(Request).where(Request.household_id == hh.id).order_by(Request.id.desc()))
        S.bot_say(db, hh, track_text(r, hh.language) if r else I.t(hh.language, "no_requests"))
        return say(db, hh, "type0")
    if c == "Ask a question":
        say(db, hh, "ask_prompt")
        return save(hh, "ask")
    if c == "Change language":
        return ask_language(db, hh, "change_language")
    if c in ("What we don't collect", "How waste is recycled", "Payment and rates"):
        key = {"What we don't collect": "faq_not_collect", "How waste is recycled": "faq_recycled",
               "Payment and rates": "faq_payment"}[c]
        return S.bot_say(db, hh, I.t(hh.language, key) + "\n\n" + I.t(hh.language, "type0"))
    # Free text: the live service answers with AI from approved FAQs. The prototype matches keywords,
    # and passes anything it can't answer to the team.
    answer = faq(text)
    if answer:
        return S.bot_say(db, hh, I.t(hh.language, answer) + "\n\n" + I.t(hh.language, "faq_more"),
                         I.opts(hh.language, "faq_more"))
    q = S.create_query(db, hh, text)
    S.bot_say(db, hh, I.t(hh.language, "passed", code=q.code) + "\n\n" + I.t(hh.language, "type0"))


def menu_prefix(text: str, lang: str) -> str | None:
    """'Track' or 'Payment' picks the one menu item that starts with it."""
    t = text.strip().lower()
    if len(t) < 4:
        return None
    english, shown = I.OPTIONS["menu"]["English"], I.opts(lang, "menu")
    hits = {english[i] for i, label in enumerate(shown) if label.lower().startswith(t)}
    hits |= {e for e in english if e.lower().startswith(t)}
    return hits.pop() if len(hits) == 1 else None


def is_button_word(text: str) -> bool:
    """A button label from another step (Skip, Confirm, a quantity...), sent when it no longer applies."""
    t = text.strip().lower()
    return any(label.lower() == t for by_lang in I.OPTIONS.values() for labels in by_lang.values() for label in labels)


def otp_again(db, hh):
    """The household typed OTP: send a fresh one for the pickup a collector has accepted."""
    r = db.scalar(select(Request).where(Request.household_id == hh.id, Request.status == "assigned",
                                        Request.stage.in_(("acknowledged", "on_the_way", "arrived")))
                  .order_by(Request.id.desc()))
    if not r:
        return S.bot_say(db, hh, I.t(hh.language, "otp_later") + "\n\n" + I.t(hh.language, "type0"))
    S.resend_otp(db, r, hh.name or "Household", who="household")


def track_text(r: Request, lang) -> str:
    if r.status == "new":
        return I.t(lang, "track_new", code=r.code)
    if r.status == "with_partner":
        return I.t(lang, "track_partner", code=r.code, partner=r.partner.name)
    if r.status == "assigned" and r.stage == "assigned":
        return I.t(lang, "track_waiting", code=r.code, partner=r.partner.name, collector=r.collector.name)
    if r.status == "assigned" and r.stage in ("on_the_way", "arrived"):
        return I.t(lang, "track_onway", code=r.code, collector=r.collector.name)
    if r.status == "assigned":
        return I.t(lang, "track_assigned", code=r.code, collector=r.collector.name, when=I.when(lang, r.scheduled_at))
    if r.status in ("collected", "rated"):
        return I.t(lang, "track_done", code=r.code, when=I.when(lang, r.collected_at), kg=f"{r.total_kg:g}")
    return I.t(lang, "track_cancelled", code=r.code)


def faq(text: str) -> str:
    low = text.lower()
    for keys, answer in FAQ:
        if any(k in low for k in keys):
            return answer
    return ""


def ask(db, hh, text, data, kind):
    if len(text) < 4:
        return say(db, hh, "ask_short")
    q = S.create_query(db, hh, text)
    S.bot_say(db, hh, I.t(hh.language, "ask_thanks", code=q.code) + "\n\n" + I.t(hh.language, "type0"))
    save(hh, "menu", {})


def material_lists(db, lang):
    mats = list(db.scalars(select(Material).order_by(Material.id)))
    return mats, [m.name for m in mats], [I.material(lang, m.name) for m in mats]


def material_flow_for(lang: str, mats: list[Material]) -> dict | None:
    items = [{"id": str(m.id), "title": I.material(lang, m.name)} for m in mats]
    return wa_gateway.material_flow(I.t(lang, "mat_button"), items)


def _extract_material_tokens(flow_json: dict) -> list[str]:
    """Extract selected material identifiers from a Material Flow nfm_reply JSON."""
    env_field = os.getenv("WA_MATERIAL_FLOW_FIELD", "").strip()
    keys = ([env_field] if env_field else []) + [
        "selected_materials", "materials", "material_ids", "material", "items",
    ]
    raw = None
    for k in keys:
        if k and k in flow_json:
            raw = flow_json[k]
            break
    if raw is None:
        return []
    if isinstance(raw, list):
        out: list[str] = []
        for item in raw:
            if isinstance(item, dict):
                val = item.get("id") or item.get("value") or item.get("title") or item.get("name") or ""
                if str(val).strip():
                    out.append(str(val).strip())
            elif str(item).strip():
                out.append(str(item).strip())
        return out
    if isinstance(raw, str):
        return [p.strip() for p in raw.split(",") if p.strip()]
    return [str(raw).strip()] if str(raw).strip() else []


def _extract_date_str(flow_json: dict) -> str:
    """Extract pickup date string from a Date Flow nfm_reply JSON."""
    env_field = os.getenv("WA_DATE_FLOW_FIELD", "").strip()
    keys = ([env_field] if env_field else []) + [
        "pickup_date", "date", "selected_date", "preferred_date",
    ]
    for k in keys:
        if k and k in flow_json and str(flow_json[k]).strip():
            return str(flow_json[k]).strip()
    return ""


def p_materials(db, hh, text, data, kind, *, flow_json: dict | None = None):
    """Pick waste types via WASTE_MATERIAL_SELECTION Flow or interactive list/text."""
    lang = hh.language
    mats = list(db.scalars(select(Material).order_by(Material.id)))
    if flow_json is not None:
        tokens = _extract_material_tokens(flow_json)
        by_key: dict[str, int] = {}
        for m in mats:
            by_key[str(m.id)] = m.id
            by_key[m.code.lower()] = m.id
            by_key[m.name.lower()] = m.id
            by_key[I.material(lang, m.name).lower()] = m.id
        matched = [by_key.get(tok.lower()) for tok in tokens]
        if not matched or None in matched:
            return S.bot_say(db, hh, I.t(lang, "mat_retry"), [I.material(lang, m.name) for m in mats],
                             flow=material_flow_for(lang, mats))
        data["materials"] = sorted(set(matched))
        return ask_qty(db, hh, data)

    picked = list(data.get("materials", []))
    left = [m for m in mats if m.id not in picked]
    english, shown = [m.name for m in left], [I.material(lang, m.name) for m in left]
    if picked:  # "Done" only makes sense once something is chosen
        english, shown = english + I.OPTIONS["mat_done"]["English"], shown + I.opts(lang, "mat_done")
    whole = I.choose(text, (english, shown), lang)
    parts = [whole] if whole else [I.choose(p.strip(), (english, shown), lang) for p in text.split(",") if p.strip()]
    if not parts or None in parts:
        return S.bot_say(db, hh, I.t(lang, "mat_retry"), shown,
                         flow=material_flow_for(lang, mats) if not picked else None)
    finished = "Done" in parts or len(parts) > 1  # several typed at once, like 1,3, means they are done choosing
    picked += [next(m.id for m in left if m.name == o) for o in parts if o != "Done"]
    data["materials"] = picked = sorted(set(picked))
    remaining = [m for m in mats if m.id not in picked]
    if finished or not remaining:
        return ask_qty(db, hh, data)
    added = ", ".join(I.material(lang, m.name) for m in mats if m.id in picked)
    S.bot_say(db, hh, I.t(lang, "mat_more", added=added),
              [I.material(lang, m.name) for m in remaining] + I.opts(lang, "mat_done"))
    save(hh, "p_materials", data)


def ask_qty(db, hh, data):
    """Ask the amount for each chosen type in turn: 'Roughly how much Plastics is it?'"""
    data["queue"], data["qty"] = list(data["materials"]), {}
    next_qty(db, hh, data)


def next_qty(db, hh, data):
    name = db.get(Material, data["queue"][0]).name
    S.bot_say(db, hh, I.t(hh.language, "qty_ask_for", material=I.material(hh.language, name)), I.opts(hh.language, "qty"))
    save(hh, "p_qty", data)


def p_qty(db, hh, text, data, kind):
    c = I.choose(text, "qty", hh.language)
    if not c:
        low = text.lower().replace("kgs", "kg")
        if "kg" not in low:  # a bare number like 9 is an option number, not a weight
            return say(db, hh, "tap_choice", "qty")
        try:
            kg = float(low.replace("kg", "").strip())
        except ValueError:
            return say(db, hh, "tap_choice", "qty")
        if not 0 < kg <= 500:
            return say(db, hh, "tap_choice", "qty")
    else:
        kg = QTY[c]
    if data.get("queue"):  # one amount per chosen type; the total decides whether a pickup is worth it
        data["qty"][str(data["queue"].pop(0))] = kg
        if data["queue"]:
            return next_qty(db, hh, data)
        kg = sum(data["qty"].values())
    data["est_kg"] = kg
    if kg < MIN_KG:
        say(db, hh, "too_little", "yesno")
        return save(hh, "p_drive", data)
    say(db, hh, "photo_ask")  # mandatory waste photo before address, date and time
    save(hh, "p_photo", data)


def has_verified_location(hh: Household) -> bool:
    return hh.lat is not None and hh.lng is not None and hh.location_verified_at is not None


def send_location_link(db: Session, hh: Household, data: dict, zone_id: int | None = None):
    zid = zone_id if zone_id is not None else data.get("zone_id")
    raw_token, _ = location_api.create_location_token(db, hh.id, purpose="pickup", zone_id=zid)
    url = location_api.build_location_url(raw_token)
    data["location_updated"] = True
    say(db, hh, "location_ask", url=url)
    save(hh, "p_location", data)


def ask_zone_for_location(db: Session, hh: Household, data: dict):
    zones = list(db.scalars(select(Zone).where(Zone.is_active == True).order_by(Zone.no)))  # noqa: E712
    S.bot_say(db, hh, I.t(hh.language, "area_ask"), [z.name for z in zones])
    save(hh, "p_zone", data)


def ask_address(db, hh, data):
    if has_verified_location(hh) and hh.address and hh.zone_id:
        say(db, hh, "saved_addr", "saved_addr", address=hh.address)
        return save(hh, "p_address", data)
    ask_zone_for_location(db, hh, data)


def p_drive(db, hh, text, data, kind):
    if I.choose(text, "yesno", hh.language) == "Yes":
        db.add(Event(request_id=None, at=S.now(), actor=hh.name or hh.phone, text=f"{hh.code} joined the next collection drive"))
        say(db, hh, "drive_yes")
    else:
        say(db, hh, "drive_no")
    menu(db, hh)


def p_address(db, hh, text, data, kind):
    c = I.choose(text, "saved_addr", hh.language)
    if c == "Yes" and hh.zone_id:
        data.update(address=hh.address, zone_id=hh.zone_id)
        return ask_date(db, hh, data)
    data["force_new_location"] = True
    ask_zone_for_location(db, hh, data)


def _wants_new_location_link(text: str) -> bool:
    t = " ".join((text or "").strip().split()).lower()
    return t in ("new link", "resend", "resend link", "send new link", "नया लिंक", "ಹೊಸ ಲಿಂಕ್", "புதிய இணைப்பு")


def p_location(db, hh, text, data, kind):
    if kind == "text":
        choice = I.choose(text, "saved_location", hh.language)
        if choice == "Use saved pin" and has_verified_location(hh):
            say(db, hh, "addr_ask")
            return save(hh, "p_address_text", data)
        if choice == "Update location" or _wants_new_location_link(text):
            return send_location_link(db, hh, data, zone_id=data.get("zone_id"))
    say(db, hh, "location_pending")
    save(hh, "p_location", data)


def p_address_text(db, hh, text, data, kind):
    if len(text) < 8 or is_button_word(text) or kind != "text":
        return say(db, hh, "addr_retry")
    data["address"] = text
    if data.get("zone_id"):
        if not hh.address or data.get("location_updated"):
            hh.address, hh.zone_id = text, data["zone_id"]
        return ask_date(db, hh, data)
    zones = list(db.scalars(select(Zone).where(Zone.is_active == True).order_by(Zone.no)))  # noqa: E712
    S.bot_say(db, hh, I.t(hh.language, "area_ask"), [z.name for z in zones])
    save(hh, "p_zone", data)


def p_zone(db, hh, text, data, kind):
    zones = list(db.scalars(select(Zone).where(Zone.is_active == True).order_by(Zone.no)))  # noqa: E712
    c = S.pick_option(text, [z.name for z in zones])
    if not c:
        return S.bot_say(db, hh, I.t(hh.language, "area_retry"), [z.name for z in zones])
    z = next(z for z in zones if z.name == c)
    data["zone_id"] = z.id
    if data.get("address"):
        if not hh.address or data.get("location_updated"):
            hh.address, hh.zone_id = data["address"], z.id
        return ask_date(db, hh, data)
    if has_verified_location(hh) and not data.get("force_new_location") and hh.zone_id == z.id:
        say(db, hh, "location_saved_addr", "saved_location")
        return save(hh, "p_location", data)
    send_location_link(db, hh, data, zone_id=z.id)


def pickup_days() -> list[date]:
    """The days a household can book: tomorrow up to DATE_MAX_DAYS ahead."""
    today = S.now().date()
    return [today + timedelta(days=n) for n in range(1, DATE_MAX_DAYS + 1)]


def date_options(lang: str = "English") -> list[tuple[str, date]]:
    """Typed/list fallback when the calendar can't be shown: the next DATE_LIST_DAYS days (a WhatsApp list holds 10)."""
    return [(I.day_label(lang, d), d) for d in pickup_days()[:DATE_LIST_DAYS]]


def time_options(lang: str = "English") -> list[tuple[str, int, int]]:
    return [(I.window_label(lang, a, b), a, b) for a, b in SLOTS]


def parse_date(text: str) -> date | None:
    """A date from the calendar (2026-11-28) or typed (28/11/2026, 28-11, 28 Nov)."""
    t = (text or "").strip().replace(",", " ")
    today = S.now().date()
    if t.isdigit() and len(t) >= 10:  # a calendar can send the date as a timestamp, in seconds or milliseconds
        try:
            return datetime.utcfromtimestamp(int(t) / (1000 if len(t) >= 13 else 1)).date()
        except (ValueError, OverflowError, OSError):
            return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            pass
    for fmt in ("%d/%m", "%d-%m", "%d %b", "%d %B", "%b %d", "%B %d", "%a %d %b"):
        try:
            d = datetime.strptime(t, fmt).date().replace(year=today.year)
        except ValueError:
            continue
        return d if d >= today else d.replace(year=today.year + 1)
    return None


def flow_for(hh, days):
    return wa_gateway.date_flow(I.t(hh.language, "date_button"), days[0], days[-1])


def ask_date(db, hh, data):
    """Date comes from a calendar (a WhatsApp Flow with a calendar picker). If the Flow isn't set up or the
    gateway refuses it, the next few days go out as a list instead."""
    days = pickup_days()
    S.bot_say(db, hh, I.t(hh.language, "date_ask"), [o for o, _ in date_options(hh.language)],
              flow=flow_for(hh, pickup_days()))
    save(hh, "p_date", data)


def p_date(db, hh, text, data, kind, *, flow_json: dict | None = None):
    lang = hh.language
    days = pickup_days()
    picked = None
    if flow_json is not None:
        raw_date = _extract_date_str(flow_json)
        picked = parse_date(raw_date)
        if picked is None:
            return S.bot_say(db, hh, I.t(lang, "date_retry", first=I.day_label(lang, days[0]), last=I.day_label(lang, days[-1])),
                             [o for o, _ in date_options(lang)], flow=flow_for(hh, days))
    else:
        for label, d in date_options(lang) + date_options():
            if text.strip().lower() == label.lower():
                picked = d
        if picked is None and text.strip().isdigit() and 1 <= int(text) <= DATE_LIST_DAYS:
            picked = days[int(text) - 1]
        picked = picked or parse_date(text)
    if picked is None:
        return S.bot_say(db, hh, I.t(lang, "tap_choice"), [o for o, _ in date_options(lang)], flow=flow_for(hh, days))
    if not days[0] <= picked <= days[-1]:
        return S.bot_say(db, hh, I.t(lang, "date_retry", first=I.day_label(lang, days[0]), last=I.day_label(lang, days[-1])),
                         [o for o, _ in date_options(lang)], flow=flow_for(hh, days))
    data["date"] = picked.isoformat()
    ask_time(db, hh, data)


def ask_time(db, hh, data):
    lang = hh.language
    day = date.fromisoformat(data["date"])
    S.bot_say(db, hh, I.t(lang, "time_ask", day=I.day_label(lang, day)), [o for o, _, _ in time_options(lang)])
    save(hh, "p_time", data)


def p_time(db, hh, text, data, kind):
    lang = hh.language
    opts = time_options(lang)
    c = S.pick_option(text, [o for o, _, _ in opts]) or S.pick_option(text, [o for o, _, _ in time_options()])
    if not c:
        return S.bot_say(db, hh, I.t(lang, "tap_choice"), [o for o, _, _ in opts])
    _, start, end = next(x for x in opts + time_options() if x[0] == c)
    day = date.fromisoformat(data["date"])
    data["slot"] = datetime(day.year, day.month, day.day, start).isoformat()
    data["slot_label"] = I.slot_label(lang, day, start, end)
    show_summary(db, hh, data)


def p_photo(db, hh, text, data, kind, *, photo_id: int | None = None, photo_failed: bool = False):
    if photo_failed:
        return say(db, hh, "photo_failed_retry")
    if kind != "photo" or photo_id is None:
        return say(db, hh, "photo_retry")
    rp = db.get(RequestPhoto, photo_id)
    if not rp or rp.household_id != hh.id:
        return say(db, hh, "photo_failed_retry")
    ids = list(data.get("photo_ids") or [])
    if photo_id not in ids:
        ids.append(photo_id)
    data["photo_ids"] = ids
    data["photo"] = True
    ask_address(db, hh, data)


def show_summary(db, hh, data):
    lang = hh.language
    mats = {m.id: m.name for m in db.scalars(select(Material))}
    zone = db.get(Zone, data["zone_id"])
    qty = data.get("qty") or {}
    if qty:  # one line per waste type with its own amount
        lines = [f"• {I.material(lang, mats[i])}, {I.t(lang, 'about_kg', kg=format(qty[str(i)], 'g'))}" for i in data["materials"]]
    else:
        lines = [f"• {', '.join(I.material(lang, mats[i]) for i in data['materials'])}, {I.t(lang, 'about_kg', kg=format(data['est_kg'], 'g'))}"]
    lines += [
        f"• {data['address']}, {zone.name}",
        f"• {data.get('slot_label') or I.when(lang, datetime.fromisoformat(data['slot']))}",
    ]
    if data.get("photo"):
        lines.append(f"• {I.t(lang, 'photo_attached')}")
    say(db, hh, "check", "confirm", lines="\n".join(lines))
    save(hh, "p_confirm", data)


def p_confirm(db, hh, text, data, kind):
    c = I.choose(text, "confirm", hh.language)
    if c == "Cancel":
        say(db, hh, "cancelled_nothing")
        return menu(db, hh)
    if c != "Confirm":
        return say(db, hh, "tap_choice", "confirm")

    # Idempotency guard: if a Request already exists for these photos/session, return it without creating a duplicate.
    existing_req = db.get(Request, data["created_request_id"]) if data.get("created_request_id") else None
    if not existing_req:
        for pid in (data.get("photo_ids") or []):
            rp = db.get(RequestPhoto, pid)
            if rp is not None and rp.household_id == hh.id and rp.request_id is not None:
                existing_req = db.get(Request, rp.request_id)
                if existing_req:
                    break
    if existing_req:
        msg_body = I.t(hh.language, "req_thanks", code=existing_req.code) + "\n\n" + I.t(hh.language, "type0")
        S.bot_say(db, hh, msg_body, send_gateway=False)
        save(hh, "menu", {})
        db.commit()
        wa_gateway.push(hh.phone, msg_body)
        return

    # Mandatory photo enforcement: do not create a booking without at least one saved RequestPhoto
    valid_photos = [
        rp for pid in (data.get("photo_ids") or [])
        if (rp := db.get(RequestPhoto, pid)) is not None and rp.household_id == hh.id and rp.request_id is None
    ]
    if not valid_photos:
        data["photo"] = False
        say(db, hh, "photo_ask")
        return save(hh, "p_photo", data)

    qty = data.get("qty") or {}
    note = ""
    if len(qty) > 1:  # several types: say how much of each
        names = {m.id: m.name for m in db.scalars(select(Material))}
        note = "; ".join(f"{names[m]}: about {qty[str(m)]:g} kg" for m in data["materials"] if str(m) in qty)[:255]

    base_code = S.next_code(db, Request, "REQ-", 4501)
    base_num = int(base_code.split("-")[-1])
    req = None
    for attempt in range(10):
        code = f"REQ-{base_num + attempt}"
        candidate = Request(
            code=code, household_id=hh.id, zone_id=data["zone_id"],
            address=data["address"], est_kg=data["est_kg"], preferred_at=datetime.fromisoformat(data["slot"]),
            has_photo=True, status="new", created_at=S.now(), note=note,
            lat=hh.lat if (hh.zone_id == data["zone_id"] or data.get("location_updated")) else None,
            lng=hh.lng if (hh.zone_id == data["zone_id"] or data.get("location_updated")) else None,
        )
        candidate.items = [RequestItem(material_id=m) for m in data["materials"]]
        try:
            with db.begin_nested():
                db.add(candidate)
                db.flush()
            req = candidate
            break
        except IntegrityError:
            continue

    if req is None:
        raise RuntimeError("Could not allocate a unique pickup request code.")

    for rp in valid_photos:
        rp.request_id = req.id
    db.flush()
    db.refresh(req)
    S.log(db, req, hh.name or hh.phone, "Requested a pickup on WhatsApp", kind="Request", who="household")
    msg_body = I.t(hh.language, "req_thanks", code=req.code) + "\n\n" + I.t(hh.language, "type0")
    S.bot_say(db, hh, msg_body, send_gateway=False)
    save(hh, "menu", {})
    db.commit()
    wa_gateway.push(hh.phone, msg_body)


def rating(text, lang):
    """1 (Poor) to 5 (Excellent) from a tapped word, or from a typed number 1 to 5."""
    c = I.choose(text, "rating", lang)
    return I.OPTIONS["rating"]["English"].index(c) + 1 if c else None


def rate_punctuality(db, hh, text, data, kind):
    n = rating(text, hh.language)
    if not n:
        return say(db, hh, "tap_choice", "rating")
    req = db.get(Request, data["request_id"])
    S.save_rating(db, req, punctuality=n)
    say(db, hh, "behaviour_ask", "rating", collector=req.collector.name)
    save(hh, "rate_behaviour", data)


def rate_behaviour(db, hh, text, data, kind):
    n = rating(text, hh.language)
    if not n:
        return say(db, hh, "tap_choice", "rating")
    req = db.get(Request, data["request_id"])
    S.save_rating(db, req, behaviour=n)
    say(db, hh, "rate_thanks")
    menu(db, hh)


def questions(db, hh, text, data, kind):
    s = db.get(Send, data.get("send_id"))
    if not s or s.status == "completed":
        return menu(db, hh)
    if S.record_answer(db, hh, s, text):
        say(db, hh, "q_thanks")
        save(hh, "menu", {})


STEPS = {
    "start": start, "language": language, "change_language": change_language, "consent": consent, "name": name,
    "age": age, "gender": gender, "q_consent": q_consent, "guardian": guardian, "menu": menu_choice, "ask": ask,
    "p_materials": p_materials, "p_qty": p_qty, "p_drive": p_drive, "p_location": p_location, "p_address": p_address,
    "p_address_text": p_address_text, "p_zone": p_zone, "p_date": p_date, "p_time": p_time, "p_photo": p_photo,
    "p_confirm": p_confirm, "rate_punctuality": rate_punctuality, "rate_behaviour": rate_behaviour,
    "questions": questions,
}