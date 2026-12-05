"""WhatsApp through the Indev gateway: send the bot's replies out, and read messages coming in.

Settings (environment or backend/.env):
  WA_GATEWAY_URL      the gateway's message URL  (API_URL in the old PHP code)
  WA_GATEWAY_KEY      the gateway's API key       (API_KEY)
  WA_WABA_NUMBER      the business number         (WABA_NUMBER), digits with country code; sent as the wabaNumber header
  WA_PHONE_NUMBER_ID  the phone number id         (PHONE_NUMBER_ID)
  WA_INBOUND_TOKEN    a secret you choose; it goes on the end of the webhook URL you give the gateway
  WA_DATE_FLOW_ID     id of the WhatsApp Flow that shows the calendar (see whatsapp_date_flow.json); without it the
                      date is asked as a list of days instead
  WA_DATE_FLOW_DRAFT  set 1 only while the Flow is still DRAFT (test numbers only); remove after publishing
  WA_DATE_FLOW_SCREEN optional: the Flow's first screen id, only if the Flow's date range should be set from here
  WA_TEST_NUMBERS     comma-separated numbers that may receive real WhatsApp messages while testing,
                      for example 919876543210. Every other household is only written to the database.

  WA_SEND_TO_ALL      set to 1 when going live: every household may then receive messages and WA_TEST_NUMBERS
                      is no longer needed. Leave it unset while testing.

Nothing is sent until WA_GATEWAY_URL and WA_GATEWAY_KEY are set, plus either WA_TEST_NUMBERS or WA_SEND_TO_ALL=1.

Both directions follow the gateway's Postman collection and the real webhook sample in wa_inbound.log.
Every send, and every error the gateway answers with, is written to backend/wa_outbound.log.
"""
import json
import logging
import os
import urllib.error
import urllib.request
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

log = logging.getLogger("pride.whatsapp")
LOG_DIR = Path(__file__).resolve().parent.parent  # backend/


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def digits10(phone: str) -> str:
    """The last 10 digits of any phone text (+91 98450 13278, 919845013278, ...)."""
    d = "".join(ch for ch in str(phone) if ch.isdigit())
    return d[-10:] if len(d) >= 10 else ""


def _send_to_all() -> bool:
    return _env("WA_SEND_TO_ALL").lower() in ("1", "true", "yes")


def _allowed(phone: str) -> bool:
    mine = digits10(phone)
    if not mine:
        return False
    if _send_to_all():  # live: every household in the database may receive messages
        return True
    return mine in {digits10(n) for n in _env("WA_TEST_NUMBERS").split(",") if n.strip()}


def enabled() -> bool:
    return bool(_env("WA_GATEWAY_URL") and _env("WA_GATEWAY_KEY") and (_env("WA_TEST_NUMBERS") or _send_to_all()))


def _note(file: str, text: str) -> None:
    """A plain log file in backend/ so you can see exactly what went out and what came in."""
    try:
        with open(LOG_DIR / file, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
    except OSError:
        pass


def as_text(body: str, options: list[str] | None) -> str:
    """The bot's message with its choices as a numbered list; the bot accepts 1, 2, 3 as answers."""
    if not options:
        return body
    lines = [f"{i}. {o}" for i, o in enumerate(options, 1)]
    return body + "\n\n" + "\n".join(lines) + "\n\nReply with the number."


# ---------------------------------------------------------------------------------------------
# 1. OUTGOING, in the formats of the gateway's own Postman collection (directApi/message).
#    Headers: wabaNumber, Key.  A text message, an interactive reply-button message (up to 3 buttons)
#    or an interactive list message (up to 10 rows).
# ---------------------------------------------------------------------------------------------
BTN_MAX, ROW_MAX, BODY_MAX = 20, 24, 1024  # WhatsApp's limits for a button title, a list row title, a body


def _headers() -> dict:
    return {"wabaNumber": _env("WA_WABA_NUMBER"), "Key": _env("WA_GATEWAY_KEY")}


def text_message(to: str, text: str) -> dict:
    return {"to": to, "type": "text", "recipient_type": "individual", "text": {"body": text}}


def interactive_message(to: str, body: str, options: list[str], list_button: str | None = None) -> dict | None:
    """Tap-buttons for 1 to 3 choices, a list for 4 to 10. None when the choices don't fit WhatsApp's limits
    (then the caller sends the numbered-text version instead)."""
    n = len(options)
    if not (1 <= n <= 10) or len(body) > BODY_MAX or len(set(options)) != n:
        return None
    base = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, "type": "interactive"}
    if n <= 3:
        if any(not o or len(o) > BTN_MAX for o in options):
            return None
        buttons = [{"type": "reply", "reply": {"id": f"opt{i}", "title": o}} for i, o in enumerate(options, 1)]
        return {**base, "interactive": {"type": "button", "body": {"text": body}, "action": {"buttons": buttons}}}
    if any(not o or len(o) > ROW_MAX for o in options):
        return None
    rows = [{"id": f"opt{i}", "title": o} for i, o in enumerate(options, 1)]
    label = (list_button or "Choose")[:BTN_MAX]  # the text on the button that opens the list
    return {**base, "interactive": {"type": "list", "body": {"text": body},
                                    "action": {"button": label, "sections": [{"title": "Choose one", "rows": rows}]}}}


def date_flow(button: str, first, last) -> dict | None:
    """Settings for the calendar Flow message, or None when WA_DATE_FLOW_ID isn't set."""
    fid = _env("WA_DATE_FLOW_ID")
    if not fid:
        return None
    return {"id": fid, "button": button[:BTN_MAX], "min_date": first.isoformat(), "max_date": last.isoformat()}


def flow_answer(response_json: str | None) -> str:
    """The date from a submitted Flow. The field is called "date" in our Flow JSON, but a builder may name it
    differently, so fall back to the first real value in the reply (the flow_token is not an answer)."""
    try:
        sent = json.loads(response_json or "{}")
    except ValueError:
        return ""
    if not isinstance(sent, dict):
        return ""
    if sent.get("date"):
        return str(sent["date"])
    for k, v in sent.items():
        if k != "flow_token" and isinstance(v, (str, int)) and str(v).strip():
            return str(v)
    return ""


def flow_message(to: str, body: str, flow: dict) -> dict:
    """An interactive Flow message: one button that opens the calendar. The chosen date comes back as an nfm_reply.

    With WA_DATE_FLOW_SCREEN set, the Flow is opened on that screen and given the min/max date; without it the
    Flow simply opens on its first screen (the date range is then whatever the Flow itself says)."""
    params = {"flow_message_version": "3", "flow_id": flow["id"], "flow_cta": flow["button"]}
    if _env("WA_DATE_FLOW_DRAFT") == "1":  # a Flow still in DRAFT only opens with this; remove once it is published
        params["mode"] = "draft"
    screen = _env("WA_DATE_FLOW_SCREEN")
    if screen:
        params.update(flow_action="navigate", flow_action_payload={
            "screen": screen, "data": {"min_date": flow["min_date"], "max_date": flow["max_date"]}})
    return {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, "type": "interactive",
            "interactive": {"type": "flow", "body": {"text": body}, "action": {"name": "flow", "parameters": params}}}


def _post(payload: dict) -> str:
    req = urllib.request.Request(_env("WA_GATEWAY_URL"), data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json",
                                          # some gateways sit behind a firewall that refuses Python's default User-Agent
                                          "User-Agent": "Mozilla/5.0 (PRIDE backend)", **_headers()})
    with urllib.request.urlopen(req, timeout=8) as r:
        body = r.read(600).decode(errors="replace")
        if '"error"' in body and '"messages"' not in body:  # the gateway says HTTP 200 even when Meta refused the message
            raise RuntimeError(f"refused by WhatsApp: {body}")
        return f"HTTP {r.status}  {body[:300]}"


def push(phone: str, body: str, options: list[str] | None = None, list_button: str | None = None,
         flow: dict | None = None) -> None:
    """Send one bot message to a household's WhatsApp. Never raises: a failed send must not break the bot.

    Choices go out as real buttons or a list when they fit; if the gateway refuses that, the same message is
    sent again as plain text with numbered choices (the bot accepts 1, 2, 3 as answers)."""
    if not enabled() or not _allowed(phone):
        return
    to = "91" + digits10(phone)
    attempts: list[tuple[str, dict]] = []
    inter = interactive_message(to, body, options, list_button) if options else None
    if flow:  # the calendar first; the list of days (or plain text) is the fallback if the gateway refuses it
        attempts.append(("flow", flow_message(to, body, flow)))
    if inter:
        attempts.append((inter["interactive"]["type"], inter))
    attempts.append(("text", text_message(to, as_text(body, options))))
    for kind, payload in attempts:
        try:
            _note("wa_outbound.log", f"to {to}  [{kind}]  {_post(payload)}")
            return
        except urllib.error.HTTPError as e:  # the gateway answered with an error; its own words say why
            why = e.read(600).decode(errors="replace")
            _note("wa_outbound.log", f"FAILED to {to}  [{kind}]  HTTP {e.code}  {why}")
            log.warning("WhatsApp send [%s] to %s failed: HTTP %s %s", kind, to, e.code, why[:200])
        except Exception as e:  # network trouble
            _note("wa_outbound.log", f"FAILED to {to}  [{kind}]  {e}")
            log.warning("WhatsApp send [%s] to %s failed: %s", kind, to, e)


# ---------------------------------------------------------------------------------------------
# 2. INCOMING. Make this read the gateway's webhook JSON (see backend/wa_inbound.log for a real sample).
# ---------------------------------------------------------------------------------------------
_seen: "OrderedDict[str, None]" = OrderedDict()  # message ids already handled (the gateway may deliver twice)


def parse_inbound(payload: dict) -> list[tuple[str, str, str]]:
    """Return [(phone_digits, text, kind), ...] from one webhook call; kind is "text" or "photo".

    Reads Meta's WhatsApp Cloud API format: entry[].changes[].value.messages[]. Delivery receipts
    (value.statuses), repeats of a message already handled, and types the bot has no use for are skipped.
    """
    out: list[tuple[str, str, str]] = []
    for entry in payload.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            for m in (change.get("value") or {}).get("messages", []) or []:
                mid = m.get("id", "")
                if mid:
                    if mid in _seen:
                        continue
                    _seen[mid] = None
                    while len(_seen) > 500:
                        _seen.popitem(last=False)
                sender, kind = m.get("from", ""), m.get("type", "")
                if kind == "text":
                    out.append((sender, (m.get("text") or {}).get("body", ""), "text"))
                elif kind == "image":
                    out.append((sender, "", "photo"))
                elif kind == "interactive":  # a tapped button or list row
                    it = m.get("interactive") or {}
                    if it.get("type") == "nfm_reply":  # a submitted Flow: the calendar's date, e.g. 2026-11-28
                        out.append((sender, flow_answer((it.get("nfm_reply") or {}).get("response_json")), "text"))
                        continue
                    pick = it.get("button_reply") or it.get("list_reply") or {}
                    out.append((sender, pick.get("title", ""), "text"))
                elif kind == "button":  # a tapped template button
                    out.append((sender, (m.get("button") or {}).get("text", ""), "text"))
    return out