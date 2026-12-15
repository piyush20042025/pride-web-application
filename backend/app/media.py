"""Secure private image storage, magic-byte validation, staged photo cleanup, and Meta Cloud API media download."""
import hashlib
import json
import logging
import os
import secrets
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import BASE_DIR
from .models import Household, RequestPhoto

log = logging.getLogger("pride.media")

STORAGE_ROOT = (BASE_DIR / "storage").resolve()
(STORAGE_ROOT / "collectors").mkdir(parents=True, exist_ok=True)
(STORAGE_ROOT / "households").mkdir(parents=True, exist_ok=True)

MAX_PHOTO_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}


def detect_image_type(data: bytes) -> tuple[str, str] | None:
    """Validate actual image bytes via magic headers. Returns (ext, mime) or None."""
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg", "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png", "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp", "image/webp"
    return None


def validate_upload(file: UploadFile) -> tuple[bytes, str, str]:
    """Read and validate an uploaded image file (bytes, extension, MIME). Raises HTTPException 400 on error."""
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    ext = Path(filename).suffix.lower() if filename else ""
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Unsupported image format. Use JPG, JPEG, PNG or WebP.")
    ctype = (file.content_type or "").split(";")[0].strip().lower()
    if ctype and ctype not in ("application/octet-stream", *ALLOWED_MIMES):
        raise HTTPException(400, "Unsupported image type. Use JPG, JPEG, PNG or WebP.")
    data = file.file.read(MAX_PHOTO_BYTES + 1)
    if not data:
        raise HTTPException(400, "The photo is empty.")
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(400, "The photo is larger than 10 MB.")
    detected = detect_image_type(data)
    if not detected:
        raise HTTPException(400, "The file is not a valid JPG, PNG or WebP image.")
    det_ext, det_mime = detected
    # Preserve .jpeg extension if user uploaded a valid JPEG as .jpeg
    final_ext = ".jpeg" if ext == ".jpeg" and det_ext == ".jpg" else det_ext
    return data, final_ext, det_mime


def validate_bytes(data: bytes) -> tuple[str, str]:
    """Validate raw image bytes (size + magic bytes). Raises ValueError on error."""
    if not data:
        raise ValueError("Image data is empty.")
    if len(data) > MAX_PHOTO_BYTES:
        raise ValueError("Image exceeds 10 MB limit.")
    detected = detect_image_type(data)
    if not detected:
        raise ValueError("Invalid image format (expected JPG, PNG, or WebP).")
    return detected


def save_private_image(subdir: str, prefix: str, data: bytes, ext: str, mime: str) -> dict:
    """Persist image bytes under backend/storage/<subdir>/ with a unique filename."""
    if subdir not in ("collectors", "households"):
        raise ValueError("Invalid storage subdirectory.")
    folder = STORAGE_ROOT / subdir
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{prefix}-{secrets.token_hex(8)}{ext}"
    dest = (folder / name).resolve()
    if not dest.is_relative_to(STORAGE_ROOT):
        raise ValueError("Invalid destination path.")
    dest.write_bytes(data)
    rel_path = f"{subdir}/{name}"
    return {
        "path": rel_path,
        "mime": mime,
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def resolve_private_path(rel_path: str) -> Path | None:
    """Safely resolve a relative storage path inside STORAGE_ROOT, preventing traversal."""
    if not rel_path or rel_path.startswith(("/", "\\")) or ".." in Path(rel_path).parts:
        return None
    candidate = (STORAGE_ROOT / rel_path).resolve()
    if not candidate.is_relative_to(STORAGE_ROOT) or not candidate.is_file():
        return None
    return candidate


def delete_private_file(rel_path: str) -> None:
    """Safely delete a file inside STORAGE_ROOT if it exists."""
    p = resolve_private_path(rel_path)
    if p is not None:
        try:
            p.unlink(missing_ok=True)
        except OSError as e:
            log.warning("Failed to remove private file %s: %s", rel_path, e)


def staged_retention_hours() -> int:
    try:
        return max(1, int(os.getenv("STAGED_PHOTO_HOURS", "24")))
    except ValueError:
        return 24


def cleanup_staged_photos(db: Session, at: datetime | None = None) -> int:
    """Remove abandoned unconfirmed staged RequestPhoto rows older than STAGED_PHOTO_HOURS.

    Never deletes confirmed photos (request_id IS NOT NULL) or photos belonging to a
    household actively confirming a booking.
    """
    now = at or datetime.now().replace(microsecond=0)
    cutoff = now - timedelta(hours=staged_retention_hours())
    stale = list(db.scalars(
        select(RequestPhoto).where(RequestPhoto.request_id.is_(None), RequestPhoto.created_at < cutoff)
    ))
    removed = 0
    for photo in stale:
        hh = db.get(Household, photo.household_id)
        if hh and (hh.chat_state == "p_confirm" or (hh.last_seen_at and hh.last_seen_at >= cutoff)):
            continue
        delete_private_file(photo.path)
        db.delete(photo)
        removed += 1
    if removed:
        log.info("Cleaned up %d abandoned staged household photo(s) older than %d h.", removed, staged_retention_hours())
    return removed


def _graph_version() -> str:
    return os.getenv("WA_GRAPH_VERSION", "v21.0").strip() or "v21.0"


def _meta_token() -> str:
    return os.getenv("WA_ACCESS_TOKEN", "").strip()


def _http_get_retry(url: str, headers: dict, max_bytes: int | None = None, max_retries: int = 2) -> bytes:
    """HTTP GET with bounded retries on transient 429/5xx or network failures."""
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if max_bytes is not None:
                    data = resp.read(max_bytes + 1)
                    if len(data) > max_bytes:
                        raise ValueError("Downloaded media exceeds 10 MB limit.")
                    return data
                return resp.read()
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, OSError) as e:
            last_err = e
            if attempt < max_retries:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise
    raise last_err or RuntimeError("Download failed")


def download_meta_media(media_id: str, direct_url: str = "") -> tuple[bytes, str, str]:
    """Download inbound WhatsApp media via Meta Graph API or Indev gateway, and validate image bytes.

    Returns (bytes, ext, mime). Raises RuntimeError/ValueError on failure.
    """
    from . import wa_gateway

    token = _meta_token()
    dl_url = (direct_url or "").strip()

    if token:
        if not media_id or not str(media_id).strip():
            if not dl_url:
                raise ValueError("Missing WhatsApp media ID.")
        auth_headers = {"Authorization": f"Bearer {token}", "User-Agent": "PRIDE-Backend/1.0"}
        if media_id and str(media_id).strip():
            meta_url = f"https://graph.facebook.com/{_graph_version()}/{media_id.strip()}"
            meta_raw = _http_get_retry(meta_url, auth_headers, max_bytes=65536)
            meta = json.loads(meta_raw.decode("utf-8"))
            dl_url = meta.get("url") or dl_url
        if not dl_url:
            raise RuntimeError("Meta Graph API did not return a media download URL.")
        data = _http_get_retry(dl_url, auth_headers, max_bytes=MAX_PHOTO_BYTES)
        ext, mime = validate_bytes(data)
        return data, ext, mime

    # Prefer verified Indev Gateway downloadAttachmentFile when Meta WA_ACCESS_TOKEN is absent
    if wa_gateway.gateway_media_enabled() and media_id and str(media_id).strip():
        data = wa_gateway.download_gateway_media(str(media_id).strip(), max_bytes=MAX_PHOTO_BYTES)
        ext, mime = validate_bytes(data)
        return data, ext, mime

    if not dl_url:
        raise RuntimeError("WA_ACCESS_TOKEN is not configured and Indev gateway media download is unavailable.")

    # Direct URL fallback only when neither Meta nor Indev media download path applies
    try:
        data = _http_get_retry(dl_url, {"User-Agent": "Mozilla/5.0 (PRIDE backend)"}, max_bytes=MAX_PHOTO_BYTES)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError(
                f"WA_ACCESS_TOKEN is not configured; inbound media URL returned HTTP {e.code}."
            ) from e
        raise
    ext, mime = validate_bytes(data)
    return data, ext, mime
