"""WhatsApp Business (Meta Cloud API) webhook: households' messages come in here.

Settings (environment or backend/.env):
  WA_VERIFY_TOKEN   any secret string; type the same one in Meta's webhook settings
  WA_APP_SECRET     the Meta app secret; every POST must be signed with it (X-Hub-Signature-256)
Until both are set the webhook answers 503, and the WhatsApp simulator is the way in.
Replies are written to the message table; sending them out through the Cloud API needs the
WhatsApp Business number and an access token, which come with the live account.
"""
import hashlib
import hmac
import json
import os

from fastapi import APIRouter, Depends, HTTPException, Query as Q, Request as HttpRequest
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import bot
from . import services as S
from .db import get_db
from .models import Household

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


def _text(m: dict) -> tuple[str, str]:
    """(text, kind) from one Cloud API message."""
    t = m.get("type")
    if t == "text":
        return m.get("text", {}).get("body", ""), "text"
    if t == "interactive":
        i = m.get("interactive", {})
        reply = i.get("button_reply") or i.get("list_reply") or {}
        return reply.get("title", ""), "text"
    if t == "button":
        return m.get("button", {}).get("text", ""), "text"
    if t == "image":
        return m.get("image", {}).get("caption", ""), "photo"
    return "", "text"  # voice, stickers etc: the bot asks again


@router.post("/whatsapp", summary="Incoming WhatsApp messages from Meta (signed)")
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
    handled = 0
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []) or []:
                digits = "".join(ch for ch in str(m.get("from", "")) if ch.isdigit())[-10:]
                if len(digits) != 10:
                    continue
                phone = f"+91 {digits[:5]} {digits[5:]}"
                hh = db.scalar(select(Household).where(Household.phone == phone))
                if not hh:
                    n = db.scalar(select(func.count()).select_from(Household)) or 0
                    hh = Household(code=f"HH-{n + 1:04d}", phone=phone, created_at=S.now(), chat_state="start")
                    db.add(hh)
                    db.flush()
                text, kind = _text(m)
                bot.handle(db, hh, text, kind)
                handled += 1
    db.commit()
    return {"ok": True, "messages": handled}  # Meta only needs a 200
