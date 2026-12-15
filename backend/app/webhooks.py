"""WhatsApp Business (Meta Cloud API) & Indev Gateway webhooks: households' messages and delivery statuses.

Settings (environment or backend/.env):
  WA_VERIFY_TOKEN   any secret string; type the same one in Meta's webhook settings
  WA_APP_SECRET     the Meta app secret; every POST must be signed with it (X-Hub-Signature-256)
  WA_INBOUND_TOKEN  shared token for the Indev gateway webhook
  WA_ACCESS_TOKEN   Meta Cloud API bearer token for downloading/uploading media
"""
import hashlib
import hmac
import json
import logging
import os

from fastapi import APIRouter, Depends, HTTPException, Query as Q, Request as HttpRequest
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import bot
from . import media as M
from . import services as S
from . import wa_gateway as G
from .db import get_db
from .models import Household, Notification, RequestPhoto, WebhookReceipt

log = logging.getLogger("pride.webhooks")
router = APIRouter(prefix="/api/webhooks", tags=["WhatsApp webhook"])


def _setting(name: str) -> str:
    v = os.getenv(name, "")
    if not v:
        raise HTTPException(503, "WhatsApp isn't connected yet.")
    return v


@router.get("/whatsapp", summary="Meta's one-time check when the webhook is registered", response_class=PlainTextResponse)
def verify(mode: str = Q("", alias="hub.mode"), token: str = Q("", alias="hub.verify_token"),
           challenge: str = Q("", alias="hub.challenge")):
    if mode == "subscribe" and hmac.compare_digest(token, _setting("WA_VERIFY_TOKEN")):
        return challenge
    raise HTTPException(403, "Verify token doesn't match.")


def _apply_statuses(db: Session, payload: dict) -> int:
    """Update Notification delivery statuses from Meta/Gateway status callbacks."""
    updated = 0
    for st in G.parse_statuses(payload):
        wamid, raw_status = st["wa_message_id"], st["status"]
        mapped = "delivered" if raw_status in ("delivered", "read") else "failed" if raw_status == "failed" else "sent"
        for note in db.scalars(select(Notification).where(Notification.wa_message_id == wamid)):
            # Never downgrade a confirmed delivered status back to sent
            if note.status == "delivered" and mapped == "sent":
                continue
            note.status = mapped
            updated += 1
    return updated


def _claim_receipt(db: Session, wa_message_id: str) -> WebhookReceipt | None:
    """Atomically claim a webhook message ID in the DB. Returns None if duplicate/in-progress."""
    if not wa_message_id:
        return None
    existing = db.get(WebhookReceipt, wa_message_id)
    if existing:
        if existing.status in ("done", "processing"):
            return None
        existing.status = "processing"
        db.flush()
        return existing
    receipt = WebhookReceipt(wa_message_id=wa_message_id, status="processing", created_at=S.now())
    db.add(receipt)
    try:
        db.flush()
        return receipt
    except IntegrityError:
        db.rollback()
        return None


def _get_or_create_household(db: Session, digits: str) -> Household:
    phone = f"+91 {digits[:5]} {digits[5:]}"
    hh = db.scalar(select(Household).where(Household.phone == phone))
    if not hh:
        n = db.scalar(select(func.count()).select_from(Household)) or 0
        hh = Household(code=f"HH-{n + 1:04d}", phone=phone, created_at=S.now(), chat_state="start")
        db.add(hh)
        db.flush()
    return hh


def _process_payload(db: Session, payload: dict) -> int:
    """Process inbound messages and delivery status updates with DB-level idempotency."""
    _apply_statuses(db, payload)
    handled = 0
    for ev in G.parse_inbound_events(payload):
        digits = G.digits10(ev["sender"])
        if not digits:
            continue
        wamid = ev["wa_message_id"]
        receipt = None
        if wamid:
            receipt = _claim_receipt(db, wamid)
            if receipt is None:
                continue  # duplicate or concurrent delivery already claimed

        hh = _get_or_create_household(db, digits)
        text, kind, media_id = ev["text"], ev["kind"], ev["media_id"]
        direct_media_url = ev.get("media_url", "")
        photo_id = None
        media_url = ""

        if kind == "photo":
            if not media_id and not direct_media_url:
                if receipt:
                    receipt.status = "failed"
                bot.handle(db, hh, text, "photo", photo_id=None, wa_message_id=wamid, photo_failed=True)
                handled += 1
                continue
            existing_photo = (
                db.scalar(select(RequestPhoto).where(RequestPhoto.household_id == hh.id, RequestPhoto.wa_media_id == media_id))
                if media_id else None
            )
            if existing_photo:
                photo_id = existing_photo.id
                media_url = existing_photo.path
            else:
                try:
                    data, ext, mime = M.download_meta_media(media_id, direct_url=direct_media_url)
                    saved = M.save_private_image("households", f"hh-{hh.id}", data, ext, mime)
                    rp = RequestPhoto(
                        request_id=None,
                        household_id=hh.id,
                        wa_media_id=media_id,
                        created_at=S.now(),
                        **saved,
                    )
                    db.add(rp)
                    db.flush()
                    photo_id = rp.id
                    media_url = rp.path
                except Exception as e:
                    log.warning("Failed to download WhatsApp media %s for %s: %s", media_id, hh.code, e)
                    if receipt:
                        receipt.status = "failed"
                    bot.handle(db, hh, text, "photo", photo_id=None, wa_message_id=wamid, photo_failed=True)
                    handled += 1
                    continue

        bot.handle(
            db, hh, text, kind,
            photo_id=photo_id, media_url=media_url, wa_message_id=wamid,
            flow_json=ev.get("flow_json"), flow_meta=ev.get("flow_meta"),
        )
        if receipt:
            receipt.status = "done"
        handled += 1

    db.commit()
    return handled


@router.post("/whatsapp", summary="Incoming WhatsApp messages & delivery statuses from Meta (signed)")
async def incoming(req: HttpRequest, db: Session = Depends(get_db)):
    raw = await req.body()
    sig = req.headers.get("X-Hub-Signature-256", "")
    good = "sha256=" + hmac.new(_setting("WA_APP_SECRET").encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, good):
        raise HTTPException(403, "Bad signature.")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Not JSON.")
    handled = _process_payload(db, payload)
    return {"ok": True, "messages": handled}


@router.post("/gateway", summary="Incoming WhatsApp messages & statuses from the Indev gateway")
async def gateway_incoming(req: HttpRequest, token: str = Q(""), db: Session = Depends(get_db)):
    """Give the gateway this URL:  https://<public-host>/api/webhooks/gateway?token=<WA_INBOUND_TOKEN>"""
    if not hmac.compare_digest(token, _setting("WA_INBOUND_TOKEN")):
        raise HTTPException(403, "Token doesn't match.")
    raw = await req.body()
    G._note("wa_inbound.log", raw.decode("utf-8", "replace")[:4000])
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Not JSON.")
    handled = _process_payload(db, payload)
    return {"ok": True, "messages": handled}
