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
import base64
import http.client
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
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


def _flow_draft(specific_env: str) -> bool:
    v = _env(specific_env)
    if v != "":
        return v == "1"
    return _env("WA_DATE_FLOW_DRAFT") == "1"


def material_flow(button: str, materials: list[dict] | None = None) -> dict | None:
    """Settings for the waste material selection Flow, or None when WA_MATERIAL_FLOW_ID isn't set."""
    fid = _env("WA_MATERIAL_FLOW_ID")
    if not fid:
        return None
    out: dict = {
        "kind": "material",
        "id": fid,
        "button": button[:BTN_MAX],
        "draft": _flow_draft("WA_MATERIAL_FLOW_DRAFT"),
        "screen": _env("WA_MATERIAL_FLOW_SCREEN"),
    }
    if materials is not None:
        out["data"] = {"materials": materials}
    return out


def date_flow(button: str, first, last) -> dict | None:
    """Settings for the calendar Flow message, or None when WA_DATE_FLOW_ID isn't set."""
    fid = _env("WA_DATE_FLOW_ID")
    if not fid:
        return None
    return {
        "kind": "date",
        "id": fid,
        "button": button[:BTN_MAX],
        "draft": _flow_draft("WA_DATE_FLOW_DRAFT"),
        "screen": _env("WA_DATE_FLOW_SCREEN"),
        "min_date": first.isoformat(),
        "max_date": last.isoformat(),
        "data": {"min_date": first.isoformat(), "max_date": last.isoformat()},
    }


def flow_answer(response_json: str | dict | None) -> str:
    """Best-effort scalar string from a submitted Flow (kept for legacy text callers)."""
    if isinstance(response_json, dict):
        sent = response_json
    else:
        try:
            sent = json.loads(response_json or "{}")
        except ValueError:
            return ""
    if not isinstance(sent, dict):
        return ""
    for key in ("pickup_date", "date", "selected_date"):
        if sent.get(key):
            return str(sent[key])
    for k, v in sent.items():
        if k != "flow_token" and isinstance(v, (str, int)) and str(v).strip():
            return str(v)
    return ""


def flow_message(to: str, body: str, flow: dict) -> dict:
    """An interactive Flow message: one button that opens a WhatsApp Flow."""
    params: dict = {"flow_message_version": "3", "flow_id": flow["id"], "flow_cta": flow["button"]}
    if flow.get("draft"):  # DRAFT Flows only open with mode=draft on test numbers; remove once published
        params["mode"] = "draft"
    screen = str(flow.get("screen") or "").strip()
    if screen:
        params.update(flow_action="navigate", flow_action_payload={"screen": screen, "data": flow.get("data") or {}})
    log.info("Sending WhatsApp Flow kind=%s id=%s draft=%s", flow.get("kind", "flow"), flow["id"], bool(flow.get("draft")))
    return {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, "type": "interactive",
            "interactive": {"type": "flow", "body": {"text": body}, "action": {"name": "flow", "parameters": params}}}


_BAD_FLOWS: dict[str, float] = {}
_HTTP_LOCAL = threading.local()


def reset_http_timing() -> None:
    _HTTP_LOCAL.gateway_ms = 0.0


def get_http_timing_ms() -> float:
    return float(getattr(_HTTP_LOCAL, "gateway_ms", 0.0))


def _post(payload: dict) -> str:
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(_env("WA_GATEWAY_URL"), data=json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Accept": "application/json",
                                              # some gateways sit behind a firewall that refuses Python's default User-Agent
                                              "User-Agent": "Mozilla/5.0 (PRIDE backend)", **_headers()})
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read(600).decode(errors="replace")
            if '"error"' in body and '"messages"' not in body:  # the gateway says HTTP 200 even when Meta refused the message
                raise RuntimeError(f"refused by WhatsApp: {body}")
            return f"HTTP {r.status}  {body[:300]}"
    finally:
        _HTTP_LOCAL.gateway_ms = get_http_timing_ms() + (time.perf_counter() - t0) * 1000.0


def push(phone: str, body: str, options: list[str] | None = None, list_button: str | None = None,
         flow: dict | None = None) -> None:
    """Send one bot message to a household's WhatsApp. Never raises: a failed send must not break the bot.

    Choices go out as real buttons or a list when they fit; if the gateway refuses that, the same message is
    sent again as plain text with numbered choices (the bot accepts 1, 2, 3 as answers).
    """
    if not enabled() or not _allowed(phone):
        return
    to = "91" + digits10(phone)
    attempts: list[tuple[str, dict]] = []
    inter = interactive_message(to, body, options, list_button) if options else None
    flow_id = str(flow.get("id") or "") if flow else ""
    now_mono = time.monotonic()
    if flow and _BAD_FLOWS.get(flow_id, 0.0) <= now_mono:
        attempts.append(("flow", flow_message(to, body, flow)))
    if inter:
        attempts.append((inter["interactive"]["type"], inter))
    attempts.append(("text", text_message(to, as_text(body, options))))
    for kind, payload in attempts:
        try:
            _note("wa_outbound.log", f"to {to}  [{kind}]  {_post(payload)}")
            return
        except urllib.error.HTTPError as e:  # the gateway answered with an error; its own words say why
            why = e.read(600).decode(errors="replace") if getattr(e, "fp", None) else str(e)
            _note("wa_outbound.log", f"FAILED to {to}  [{kind}]  HTTP {e.code}  {why}")
            log.warning("WhatsApp send [%s] to %s failed: HTTP %s %s", kind, to, e.code, why[:200])
        except Exception as e:  # network trouble or invalid flow_id
            msg = str(e)
            if kind == "flow" and flow_id and ("flow_id" in msg or "131009" in msg or "Flow rejected" in msg):
                cooldown = int(_env("WA_FLOW_COOLDOWN_SEC") or "300")
                _BAD_FLOWS[flow_id] = time.monotonic() + max(0, cooldown)
            _note("wa_outbound.log", f"FAILED to {to}  [{kind}]  {e}")
            log.warning("WhatsApp send [%s] to %s failed: %s", kind, to, e)


# ---------------------------------------------------------------------------------------------
# 2. INCOMING. Reads Meta Cloud API / Indev gateway webhook JSON.
# ---------------------------------------------------------------------------------------------
_seen: "OrderedDict[str, None]" = OrderedDict()


def parse_inbound(payload: dict) -> list[tuple[str, str, str]]:
    """Return [(phone_digits, text, kind), ...] from one webhook call; kind is "text" or "photo"."""
    return [(e["sender"], e["text"], e["kind"]) for e in parse_inbound_events(payload)]


def parse_inbound_events(payload: dict) -> list[dict]:
    """Parse Meta Cloud API / Indev gateway messages into structured event dicts.

    Database-level idempotency is enforced by webhooks.py using wa_message_id.
    """
    out: list[dict] = []
    for entry in payload.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            for m in (change.get("value") or {}).get("messages", []) or []:
                mid = str(m.get("id", "") or "")
                sender, kind = str(m.get("from", "") or ""), str(m.get("type", "") or "")
                if kind == "text":
                    out.append({"wa_message_id": mid, "sender": sender,
                                "text": (m.get("text") or {}).get("body", ""), "kind": "text", "media_id": "", "media_url": "",
                                "flow_json": None, "flow_meta": None})
                elif kind == "image":
                    img = m.get("image") or {}
                    out.append({"wa_message_id": mid, "sender": sender,
                                "text": img.get("caption", ""), "kind": "photo",
                                "media_id": str(img.get("id", "") or ""),
                                "media_url": str(img.get("url", "") or ""),
                                "flow_json": None, "flow_meta": None})
                elif kind == "interactive":  # a tapped button or list row or Flow nfm_reply
                    it = m.get("interactive") or {}
                    if it.get("type") == "nfm_reply":
                        nfm = it.get("nfm_reply") or {}
                        raw_json = nfm.get("response_json")
                        if isinstance(raw_json, dict):
                            flow_json = raw_json
                        else:
                            try:
                                parsed = json.loads(raw_json or "{}")
                                flow_json = parsed if isinstance(parsed, dict) else {}
                            except ValueError:
                                flow_json = {}
                        flow_meta = {"name": str(nfm.get("name", "") or ""), "body": str(nfm.get("body", "") or "")}
                        log.info("Inbound nfm_reply name=%s fields=%s", flow_meta["name"], sorted(flow_json.keys()))
                        out.append({"wa_message_id": mid, "sender": sender,
                                    "text": flow_answer(flow_json),
                                    "kind": "text", "media_id": "", "media_url": "",
                                    "flow_json": flow_json, "flow_meta": flow_meta})
                        continue
                    pick = it.get("button_reply") or it.get("list_reply") or {}
                    out.append({"wa_message_id": mid, "sender": sender,
                                "text": pick.get("title", ""), "kind": "text", "media_id": "", "media_url": "",
                                "flow_json": None, "flow_meta": None})
                elif kind == "button":  # a tapped template button
                    out.append({"wa_message_id": mid, "sender": sender,
                                "text": (m.get("button") or {}).get("text", ""), "kind": "text", "media_id": "", "media_url": "",
                                "flow_json": None, "flow_meta": None})
    return out


def parse_statuses(payload: dict) -> list[dict]:
    """Extract delivery status updates from entry[].changes[].value.statuses[]."""
    out: list[dict] = []
    for entry in payload.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            for st in (change.get("value") or {}).get("statuses", []) or []:
                mid = str(st.get("id", "") or "")
                status = str(st.get("status", "") or "").lower()
                if mid and status:
                    out.append({"wa_message_id": mid, "status": status})
    return out


# ---------------------------------------------------------------------------------------------
# 3. META CLOUD API MEDIA UPLOAD & IMAGE MESSAGING
# ---------------------------------------------------------------------------------------------

def meta_enabled() -> bool:
    return bool(_env("WA_ACCESS_TOKEN") and _env("WA_PHONE_NUMBER_ID"))


def _graph_version() -> str:
    return _env("WA_GRAPH_VERSION") or "v21.0"


def upload_meta_media(file_bytes: bytes, mime: str, filename: str = "collector.jpg", max_retries: int = 1) -> str:
    """Upload image bytes to Meta WhatsApp Cloud API /{phone_number_id}/media and return media_id."""
    token = _env("WA_ACCESS_TOKEN")
    phone_id = _env("WA_PHONE_NUMBER_ID")
    if not token or not phone_id:
        raise RuntimeError("WA_ACCESS_TOKEN or WA_PHONE_NUMBER_ID is not configured.")
    boundary = f"----pride{uuid.uuid4().hex}"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"messaging_product\"\r\n\r\nwhatsapp\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"type\"\r\n\r\n{mime}\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    url = f"https://graph.facebook.com/{_graph_version()}/{phone_id}/media"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "PRIDE-Backend/1.0",
    }
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                res = json.loads(r.read().decode("utf-8"))
                mid = str(res.get("id", "") or "")
                if not mid:
                    raise RuntimeError("Meta media upload did not return a media id.")
                return mid
        except urllib.error.HTTPError as e:
            last_err = e
            why = e.read(400).decode(errors="replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                continue
            raise RuntimeError(f"Meta media upload HTTP {e.code}: {why}")
        except (urllib.error.URLError, OSError) as e:
            last_err = e
            if attempt < max_retries:
                continue
            raise RuntimeError(f"Meta media upload network error: {e}")
    raise RuntimeError(str(last_err or "Meta media upload failed"))


def _gateway_upload_url() -> str:
    explicit = _env("WA_GATEWAY_MEDIA_URL")
    if explicit:
        return explicit
    msg_url = _env("WA_GATEWAY_URL")
    if msg_url.endswith("/message"):
        return msg_url[:-len("/message")] + "/uploadMedia"
    return msg_url.rstrip("/") + "/uploadMedia"


def _gateway_download_url() -> str:
    explicit = _env("WA_GATEWAY_DOWNLOAD_URL")
    if explicit:
        return explicit
    msg_url = _env("WA_GATEWAY_URL")
    if msg_url.endswith("/message"):
        return msg_url[:-len("/message")] + "/downloadAttachmentFile"
    return msg_url.rstrip("/") + "/downloadAttachmentFile"


def gateway_media_enabled() -> bool:
    return bool(_env("WA_GATEWAY_URL") and _env("WA_GATEWAY_KEY"))


def download_gateway_media(media_id: str, max_bytes: int = 10 * 1024 * 1024, max_retries: int = 2) -> bytes:
    """Download inbound WhatsApp media bytes via Indev gateway /downloadAttachmentFile?mediaId=..."""
    if not media_id or not str(media_id).strip():
        raise ValueError("Missing WhatsApp media ID.")
    url_base = _gateway_download_url()
    if not url_base or not _env("WA_GATEWAY_KEY"):
        raise RuntimeError("WA_GATEWAY_URL or WA_GATEWAY_KEY is not configured.")

    url = f"{url_base}?mediaId={urllib.parse.quote(str(media_id).strip())}"
    headers = {
        **_headers(),
        "User-Agent": "Mozilla/5.0 (PRIDE backend)",
        "Accept": "*/*",
    }
    last_err: Exception | None = None
    raw_resp: bytes | None = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=b"", headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw_resp = r.read()
                break
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(0.5 * (attempt + 1))
                continue
            why = e.read(300).decode("utf-8", errors="replace")
            raise RuntimeError(f"Gateway media download HTTP {e.code}: {why}") from e
        except (urllib.error.URLError, OSError) as e:
            last_err = e
            if attempt < max_retries:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise RuntimeError(f"Gateway media download network error: {e}") from e

    if raw_resp is None:
        raise RuntimeError(str(last_err or "Gateway media download failed"))

    try:
        payload = json.loads(raw_resp.decode("utf-8"))
    except Exception as e:
        raise RuntimeError("Gateway media download returned invalid JSON.") from e

    if not isinstance(payload, dict) or "file" not in payload or payload["file"] is None:
        raise RuntimeError("Gateway media response did not contain a 'file' field.")

    fval = payload["file"]
    if isinstance(fval, list):
        if len(fval) > max_bytes:
            raise ValueError("Downloaded media exceeds 10 MB limit.")
        try:
            data = bytes((int(x) & 0xFF) for x in fval)
        except (TypeError, ValueError) as e:
            raise RuntimeError("Malformed numeric byte array in gateway media response.") from e
    elif isinstance(fval, str):
        b64_str = fval.split(",", 1)[-1] if fval.startswith("data:") else fval
        try:
            data = base64.b64decode(b64_str, validate=True)
        except Exception as e:
            raise RuntimeError("Malformed base64 string in gateway media response.") from e
        if len(data) > max_bytes:
            raise ValueError("Downloaded media exceeds 10 MB limit.")
    else:
        raise RuntimeError("Unsupported 'file' type in gateway media response.")

    if not data:
        raise ValueError("Downloaded media is empty.")
    return data


def upload_gateway_media(file_bytes: bytes, mime: str, filename: str = "collector.jpg", max_retries: int = 1) -> str:
    """Upload image bytes to Indev gateway /uploadMedia and return media_id."""
    url = _gateway_upload_url()
    if not url or not _env("WA_GATEWAY_KEY"):
        raise RuntimeError("WA_GATEWAY_URL or WA_GATEWAY_KEY is not configured.")
    boundary = f"----pride{uuid.uuid4().hex}"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
    headers = {
        **_headers(),
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "Mozilla/5.0 (PRIDE backend)",
    }
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                res = json.loads(r.read().decode("utf-8"))
                mid = str(res.get("id", "") or "")
                if not mid:
                    raise RuntimeError(f"Gateway media upload did not return a media id: {res}")
                return mid
        except urllib.error.HTTPError as e:
            last_err = e
            why = e.read(400).decode(errors="replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                continue
            raise RuntimeError(f"Gateway media upload HTTP {e.code}: {why}")
        except (urllib.error.URLError, OSError) as e:
            last_err = e
            if attempt < max_retries:
                continue
            raise RuntimeError(f"Gateway media upload network error: {e}")
    raise RuntimeError(str(last_err or "Gateway media upload failed"))


def send_gateway_image(phone: str, file_bytes: bytes, mime: str, filename: str, caption: str) -> dict:
    """Upload collector photo to Indev gateway /uploadMedia and send an image message."""
    if not enabled():
        return {"status": "skipped", "wa_message_id": "", "error": "WhatsApp gateway is not configured"}
    if not _allowed(phone):
        return {"status": "skipped", "wa_message_id": "", "error": "Recipient not in WA_TEST_NUMBERS"}

    to = "91" + digits10(phone)
    try:
        media_id = upload_gateway_media(file_bytes, mime, filename)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "image",
            "image": {"id": media_id, "caption": (caption or "")[:1024]},
        }
        req = urllib.request.Request(
            _env("WA_GATEWAY_URL"),
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (PRIDE backend)",
                **_headers(),
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read(1000).decode("utf-8", errors="replace")
            if '"error"' in raw and '"messages"' not in raw:
                raise RuntimeError(f"refused by WhatsApp: {raw}")
            res = json.loads(raw)
            wamid = str(((res.get("messages") or [{}])[0]).get("id", "") or "")
            _note("wa_outbound.log", f"to {to}  [image]  HTTP {r.status}  wamid={wamid}")
            return {"status": "sent", "wa_message_id": wamid, "error": ""}
    except urllib.error.HTTPError as e:
        why = e.read(400).decode(errors="replace")
        _note("wa_outbound.log", f"FAILED to {to}  [image]  HTTP {e.code}  {why}")
        log.warning("Gateway image send to %s failed: HTTP %s", to, e.code)
        return {"status": "failed", "wa_message_id": "", "error": f"HTTP {e.code}"}
    except Exception as e:
        _note("wa_outbound.log", f"FAILED to {to}  [image]  {e}")
        log.warning("Gateway image send to %s failed: %s", to, e)
        return {"status": "failed", "wa_message_id": "", "error": str(e)[:200]}


def send_meta_image(phone: str, file_bytes: bytes, mime: str, filename: str, caption: str) -> dict:
    """Upload collector photo to Meta Cloud API (or Indev gateway) and send an image message with caption.

    Returns {"status": "sent" | "failed" | "skipped", "wa_message_id": str, "error": str}.
    Never treats API acceptance as final delivery ("sent" is updated to "delivered" via webhook).
    """
    if not meta_enabled():
        if enabled():
            return send_gateway_image(phone, file_bytes, mime, filename, caption)
        return {"status": "skipped", "wa_message_id": "", "error": "Meta Cloud API credentials not configured"}
    if not (_send_to_all() or _allowed(phone)):
        return {"status": "skipped", "wa_message_id": "", "error": "Recipient not in WA_TEST_NUMBERS"}

    to = "91" + digits10(phone)
    try:
        media_id = upload_meta_media(file_bytes, mime, filename)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "image",
            "image": {"id": media_id, "caption": (caption or "")[:1024]},
        }
        url = f"https://graph.facebook.com/{_graph_version()}/{_env('WA_PHONE_NUMBER_ID')}/messages"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {_env('WA_ACCESS_TOKEN')}",
                "Content-Type": "application/json",
                "User-Agent": "PRIDE-Backend/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.loads(r.read().decode("utf-8"))
            wamid = str(((res.get("messages") or [{}])[0]).get("id", "") or "")
            _note("wa_outbound.log", f"to {to}  [image]  HTTP {r.status}  wamid={wamid}")
            return {"status": "sent", "wa_message_id": wamid, "error": ""}
    except urllib.error.HTTPError as e:
        why = e.read(400).decode(errors="replace")
        _note("wa_outbound.log", f"FAILED to {to}  [image]  HTTP {e.code}  {why}")
        log.warning("Meta image send to %s failed: HTTP %s", to, e.code)
        return {"status": "failed", "wa_message_id": "", "error": f"HTTP {e.code}"}
    except Exception as e:
        _note("wa_outbound.log", f"FAILED to {to}  [image]  {e}")
        log.warning("Meta image send to %s failed: %s", to, e)
        return {"status": "failed", "wa_message_id": "", "error": str(e)[:200]}
