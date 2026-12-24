"""Super Admin Dynamic Zone Management APIs: Draft -> Approve -> Publish, GIS datasets, GeoJSON import, and rollback."""

import json
from pathlib import Path
import re
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query as Q, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from . import activity as A
from . import services as S
from . import zone_geometry as ZG
from .auth import superadmin
from .db import get_db
from .masters import audit, zone_out
from .models import User, Zone, ZoneBoundaryVersion

router = APIRouter(prefix="/api", tags=["Dynamic Zone Management"])

DATA_DIR = Path(__file__).resolve().parent / "data"
LOCAL_GIS_PATH = DATA_DIR / "bbmp_243_wards.geojson"
GIS_UPLOAD_DIR = DATA_DIR / "gis_uploads"
GIS_MAX_BYTES = 25 * 1024 * 1024
ZONE_GEOJSON_MAX_BYTES = 5 * 1024 * 1024


class BoundaryDraftIn(BaseModel):
    source_type: str = "manual"  # manual | gis_wards | imported
    geojson: dict | None = None
    ward_codes: list[str] = []
    dataset_id: str = "local_bbmp_243"
    lock_version: int | None = None


class WorkflowConfirmIn(BaseModel):
    lock_version: int | None = None
    confirm_overlap_override: bool = False
    override_reason: str = ""


def _iso(dt) -> str | None:
    return dt.isoformat(timespec="seconds") if dt else None


def _version_summary(bv: ZoneBoundaryVersion, *, include_geojson: bool = False) -> dict:
    out = {
        "id": bv.id,
        "zone_id": bv.zone_id,
        "version_no": bv.version_no,
        "status": bv.status,
        "source_type": bv.source_type,
        "ward_codes": json.loads(bv.ward_codes or "[]"),
        "lock_version": bv.lock_version,
        "created_by": bv.created_by,
        "approved_by": bv.approved_by,
        "published_by": bv.published_by,
        "created_at": _iso(bv.created_at),
        "approved_at": _iso(bv.approved_at),
        "published_at": _iso(bv.published_at),
    }
    if include_geojson:
        out["validation_geojson"] = json.loads(bv.validation_geojson)
        out["display_geojson"] = json.loads(bv.display_geojson)
    return out


def _gis_dataset_path(dataset_id: str) -> tuple[Path, dict]:
    if dataset_id == "local_bbmp_243":
        if not LOCAL_GIS_PATH.exists():
            raise HTTPException(404, "Local BBMP 243-ward GIS dataset not found.")
        return LOCAL_GIS_PATH, {
            "id": "local_bbmp_243",
            "label": "KSRSAC BBMP 243-Ward Delimitation (2022, Provisional)",
            "source_type": "local",
            "is_provisional": True,
        }
    safe_id = re.sub(r"[^a-zA-Z0-9_\-]", "", dataset_id or "")
    meta_path = GIS_UPLOAD_DIR / f"{safe_id}.meta.json"
    geo_path = GIS_UPLOAD_DIR / f"{safe_id}.geojson"
    if not safe_id or not meta_path.exists() or not geo_path.exists():
        raise HTTPException(404, "GIS dataset not found.")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return geo_path, meta


def _ward_props(feat: dict, idx: int) -> tuple[str, str]:
    p = feat.get("properties") or {}
    code = str(p.get("KGISWardNo") or p.get("WARD_NO") or p.get("ward_no") or p.get("code") or (idx + 1))
    name = str(p.get("KGISWardName") or p.get("WARD_NAME") or p.get("ward_name") or p.get("name") or f"Ward {code}")
    return code, name


def _build_geometries_from_input(z: Zone, body: BoundaryDraftIn) -> tuple[dict, dict, list[str], str]:
    src = (body.source_type or "manual").strip().lower()
    if src not in ("manual", "gis_wards", "imported"):
        raise HTTPException(400, "source_type must be manual, gis_wards, or imported.")

    if src == "gis_wards":
        codes = [str(c).strip() for c in (body.ward_codes or []) if str(c).strip()]
        if not codes:
            raise HTTPException(400, "Select at least one ward.")
        geo_path, meta = _gis_dataset_path(body.dataset_id)
        fc = json.loads(geo_path.read_text(encoding="utf-8"))
        by_code = {}
        for idx, feat in enumerate(fc.get("features") or []):
            wcode, wname = _ward_props(feat, idx)
            by_code[wcode] = (feat, wname)
        polys = []
        ward_names = []
        for c in codes:
            if c not in by_code:
                raise HTTPException(400, f"Ward code '{c}' not found in dataset '{body.dataset_id}'.")
            feat, wname = by_code[c]
            try:
                geom = ZG.validate_geometry(feat.get("geometry"))
            except ZG.GeoValidationError as e:
                raise HTTPException(400, f"Invalid geometry in GIS ward {c}: {e}")
            ward_names.append(wname)
            if geom["type"] == "Polygon":
                polys.append(geom["coordinates"])
            else:
                polys.extend(geom["coordinates"])
        val_geom = {"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1 else {"type": "MultiPolygon", "coordinates": polys}
        disp_geom = ZG.dissolve_multipolygon(val_geom)
        props = {
            "zone_id": z.id, "zone_no": z.no, "code": z.code, "name": z.name,
            "wards": codes, "ward_names": ward_names,
            "dataset_id": body.dataset_id, "status": "PROVISIONAL",
        }
        return (
            {"type": "Feature", "properties": props, "geometry": val_geom},
            {"type": "Feature", "properties": {**props, "geometry_role": "display_dissolved"}, "geometry": disp_geom},
            codes,
            src,
        )

    # manual or imported GeoJSON
    if not body.geojson:
        raise HTTPException(400, "Provide a valid GeoJSON object.")
    raw_size = len(json.dumps(body.geojson).encode("utf-8"))
    if raw_size > ZONE_GEOJSON_MAX_BYTES:
        raise HTTPException(413, "GeoJSON payload exceeds 5 MB limit.")
    try:
        val_geom = ZG.extract_geometry_from_geojson(body.geojson)
    except ZG.GeoValidationError as e:
        raise HTTPException(422, str(e))
    disp_geom = ZG.dissolve_multipolygon(val_geom) if val_geom["type"] == "MultiPolygon" else val_geom
    props = {"zone_id": z.id, "zone_no": z.no, "code": z.code, "name": z.name, "source_type": src}
    return (
        {"type": "Feature", "properties": props, "geometry": val_geom},
        {"type": "Feature", "properties": {**props, "geometry_role": "display_dissolved"}, "geometry": disp_geom},
        [],
        src,
    )


def _check_overlaps(db: Session, zid: int, candidate_val_feat: dict) -> list[dict]:
    cand_geom = candidate_val_feat.get("geometry")
    conflicts = []
    other_zones = list(db.scalars(
        select(Zone).where(Zone.id != zid, Zone.is_active == True, Zone.published_version_id.isnot(None)).order_by(Zone.no)  # noqa: E712
    ))
    for oz in other_zones:
        pv = db.get(ZoneBoundaryVersion, oz.published_version_id)
        if not pv:
            continue
        other_feat = json.loads(pv.validation_geojson)
        overlaps, detail = ZG.geometries_overlap(cand_geom, other_feat.get("geometry"))
        if overlaps:
            conflicts.append({
                "zone_id": oz.id,
                "zone_no": oz.no,
                "code": oz.code,
                "name": oz.name,
                "published_version_id": pv.id,
                **(detail or {}),
            })
    return conflicts


# ---------------------------------------------------------------- Zone Details & History

@router.get("/zones/{zid}", summary="Get individual zone details (Super Admin)")
def get_zone_detail(zid: int, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    z = db.get(Zone, zid)
    if not z:
        raise HTTPException(404, "Zone not found.")
    data = zone_out(db, z)
    pv = db.get(ZoneBoundaryVersion, z.published_version_id) if z.published_version_id else None
    draft = db.scalar(
        select(ZoneBoundaryVersion)
        .where(ZoneBoundaryVersion.zone_id == z.id, ZoneBoundaryVersion.status.in_(("draft", "approved")))
        .order_by(ZoneBoundaryVersion.version_no.desc())
    )
    data["published_version"] = _version_summary(pv, include_geojson=True) if pv else None
    data["latest_draft"] = _version_summary(draft, include_geojson=True) if draft else None
    return data


@router.get("/zones/{zid}/boundaries", summary="List boundary version history for a zone (Super Admin)")
def list_zone_boundaries(
    zid: int,
    limit: int = Q(20, ge=1, le=100),
    offset: int = Q(0, ge=0),
    user: User = Depends(superadmin),
    db: Session = Depends(get_db),
):
    z = db.get(Zone, zid)
    if not z:
        raise HTTPException(404, "Zone not found.")
    total = db.scalar(select(func.count()).select_from(ZoneBoundaryVersion).where(ZoneBoundaryVersion.zone_id == zid)) or 0
    rows = list(db.scalars(
        select(ZoneBoundaryVersion)
        .where(ZoneBoundaryVersion.zone_id == zid)
        .order_by(ZoneBoundaryVersion.version_no.desc())
        .offset(offset)
        .limit(limit)
    ))
    return {"zone_id": zid, "total": total, "limit": limit, "offset": offset, "items": [_version_summary(r) for r in rows]}


@router.get("/zones/{zid}/boundaries/{vid}", summary="Get individual boundary version details (Super Admin)")
def get_boundary_version(zid: int, vid: int, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    bv = db.get(ZoneBoundaryVersion, vid)
    if not bv or bv.zone_id != zid:
        raise HTTPException(404, "Boundary version not found.")
    return _version_summary(bv, include_geojson=True)


# ---------------------------------------------------------------- Draft Create / Edit / Delete

@router.post("/zones/{zid}/boundaries/draft", status_code=201, summary="Create a new draft boundary version (Super Admin)")
def create_boundary_draft(zid: int, body: BoundaryDraftIn, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    z = db.get(Zone, zid)
    if not z:
        raise HTTPException(404, "Zone not found.")
    val_feat, disp_feat, ward_codes, src = _build_geometries_from_input(z, body)
    next_ver = (db.scalar(select(func.max(ZoneBoundaryVersion.version_no)).where(ZoneBoundaryVersion.zone_id == zid)) or 0) + 1
    now = S.now()
    bv = ZoneBoundaryVersion(
        zone_id=zid,
        version_no=next_ver,
        status="draft",
        validation_geojson=json.dumps(val_feat, separators=(",", ":")),
        display_geojson=json.dumps(disp_feat, separators=(",", ":")),
        ward_codes=json.dumps(ward_codes),
        source_type=src,
        lock_version=1,
        created_by=user.id,
        created_at=now,
    )
    db.add(bv)
    db.flush()
    action_label = "Imported GeoJSON" if src == "imported" else ("Selected GIS wards" if src == "gis_wards" else "Created manual draft")
    audit(db, user, f"{action_label} for zone {z.name} (v{bv.version_no})")
    db.commit()
    return _version_summary(bv, include_geojson=True)


@router.put("/zones/{zid}/boundaries/{vid}", summary="Edit an existing draft boundary version (Super Admin)")
def update_boundary_draft(zid: int, vid: int, body: BoundaryDraftIn, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    bv = db.get(ZoneBoundaryVersion, vid)
    if not bv or bv.zone_id != zid:
        raise HTTPException(404, "Boundary version not found.")
    if bv.status != "draft":
        raise HTTPException(409, f"Only draft boundaries can be edited (current status: {bv.status}).")
    if body.lock_version is None:
        raise HTTPException(400, "lock_version is required when updating a draft boundary.")

    z = db.get(Zone, zid)
    val_feat, disp_feat, ward_codes, src = _build_geometries_from_input(z, body)
    res = db.execute(
        update(ZoneBoundaryVersion)
        .where(
            ZoneBoundaryVersion.id == vid,
            ZoneBoundaryVersion.zone_id == zid,
            ZoneBoundaryVersion.status == "draft",
            ZoneBoundaryVersion.lock_version == body.lock_version,
        )
        .values(
            validation_geojson=json.dumps(val_feat, separators=(",", ":")),
            display_geojson=json.dumps(disp_feat, separators=(",", ":")),
            ward_codes=json.dumps(ward_codes),
            source_type=src,
            lock_version=body.lock_version + 1,
        )
    )
    if res.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Draft was modified by another admin. Reload and try again.")
    audit(db, user, f"Edited draft boundary for zone {z.name} (v{bv.version_no})")
    db.commit()
    db.expire(bv)
    return _version_summary(db.get(ZoneBoundaryVersion, vid), include_geojson=True)


@router.delete("/zones/{zid}/boundaries/{vid}", summary="Delete an unreferenced draft boundary (Super Admin)")
def delete_boundary_version(zid: int, vid: int, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    bv = db.get(ZoneBoundaryVersion, vid)
    if not bv or bv.zone_id != zid:
        raise HTTPException(404, "Boundary version not found.")
    z = db.get(Zone, zid)
    if bv.status == "published" or (z and z.published_version_id == bv.id):
        raise HTTPException(409, "Cannot delete a published or currently active boundary version.")
    if bv.status != "draft":
        raise HTTPException(409, "Historical approved/archived boundary versions cannot be deleted.")
    db.delete(bv)
    audit(db, user, f"Deleted draft boundary v{bv.version_no} for zone {z.name}")
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- Overlap, Approve, Publish, Rollback

@router.get("/zones/{zid}/boundaries/{vid}/overlap-check", summary="Check boundary overlap against active published zones")
def overlap_check(zid: int, vid: int, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    bv = db.get(ZoneBoundaryVersion, vid)
    if not bv or bv.zone_id != zid:
        raise HTTPException(404, "Boundary version not found.")
    conflicts = _check_overlaps(db, zid, json.loads(bv.validation_geojson))
    return {"has_overlap": bool(conflicts), "conflicts": conflicts}


@router.post("/zones/{zid}/boundaries/{vid}/approve", summary="Approve a draft boundary version (Super Admin)")
def approve_boundary(zid: int, vid: int, body: WorkflowConfirmIn, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    bv = db.get(ZoneBoundaryVersion, vid)
    if not bv or bv.zone_id != zid:
        raise HTTPException(404, "Boundary version not found.")
    if bv.status != "draft":
        raise HTTPException(409, f"Only draft versions can be approved (current status: {bv.status}).")
    if body.lock_version is not None and bv.lock_version != body.lock_version:
        raise HTTPException(409, "Draft was modified by another admin. Reload and try again.")

    z = db.get(Zone, zid)
    conflicts = _check_overlaps(db, zid, json.loads(bv.validation_geojson))
    if conflicts and not body.confirm_overlap_override:
        raise HTTPException(
            409,
            detail={
                "message": "Boundary overlaps with active published zone(s). Confirm override to approve.",
                "has_overlap": True,
                "conflicts": conflicts,
            },
        )

    now = S.now()
    res = db.execute(
        update(ZoneBoundaryVersion)
        .where(
            ZoneBoundaryVersion.id == vid,
            ZoneBoundaryVersion.status == "draft",
            ZoneBoundaryVersion.lock_version == bv.lock_version,
        )
        .values(status="approved", approved_by=user.id, approved_at=now, lock_version=bv.lock_version + 1)
    )
    if res.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Concurrent update detected while approving boundary.")

    if conflicts:
        conflict_ids = [c["zone_id"] for c in conflicts]
        A.act(
            db,
            "Admin change",
            f"Overlap override on approve: zone_id={zid}, conflicts={conflict_ids}, "
            f"user_id={user.id}, at={_iso(now)}, reason={body.override_reason[:120]}",
        )
    audit(db, user, f"Approved boundary v{bv.version_no} for zone {z.name}")
    db.commit()
    db.expire(bv)
    return _version_summary(db.get(ZoneBoundaryVersion, vid))


@router.post("/zones/{zid}/boundaries/{vid}/publish", summary="Publish an approved boundary version atomically (Super Admin)")
def publish_boundary(zid: int, vid: int, body: WorkflowConfirmIn, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    bv = db.get(ZoneBoundaryVersion, vid)
    if not bv or bv.zone_id != zid:
        raise HTTPException(404, "Boundary version not found.")
    if bv.status != "approved":
        raise HTTPException(409, f"Only approved versions can be published (current status: {bv.status}).")
    if body.lock_version is not None and bv.lock_version != body.lock_version:
        raise HTTPException(409, "Boundary version was modified concurrently. Reload and try again.")

    z = db.get(Zone, zid)
    val_feat = json.loads(bv.validation_geojson)
    conflicts = _check_overlaps(db, zid, val_feat)
    if conflicts and not body.confirm_overlap_override:
        raise HTTPException(
            409,
            detail={
                "message": "Boundary overlaps with active published zone(s). Confirm override to publish.",
                "has_overlap": True,
                "conflicts": conflicts,
            },
        )

    now = S.now()
    try:
        # 1. Promote approved version -> published atomically
        res = db.execute(
            update(ZoneBoundaryVersion)
            .where(
                ZoneBoundaryVersion.id == vid,
                ZoneBoundaryVersion.zone_id == zid,
                ZoneBoundaryVersion.status == "approved",
                ZoneBoundaryVersion.lock_version == bv.lock_version,
            )
            .values(status="published", published_by=user.id, published_at=now, lock_version=bv.lock_version + 1)
        )
        if res.rowcount != 1:
            db.rollback()
            raise HTTPException(409, "Concurrent publication conflict. Reload and try again.")

        # 2. Archive previously published version(s) for this zone
        db.execute(
            update(ZoneBoundaryVersion)
            .where(
                ZoneBoundaryVersion.zone_id == zid,
                ZoneBoundaryVersion.id != vid,
                ZoneBoundaryVersion.status == "published",
            )
            .values(status="archived")
        )

        # 3. Point zone.published_version_id -> vid and activate zone
        lat_c, lng_c = ZG.geometry_centroid(val_feat["geometry"])
        z.published_version_id = vid
        z.is_active = True
        z.lat = lat_c
        z.lng = lng_c

        if conflicts:
            conflict_ids = [c["zone_id"] for c in conflicts]
            A.act(
                db,
                "Admin change",
                f"Overlap override on publish: zone_id={zid}, conflicts={conflict_ids}, "
                f"user_id={user.id}, at={_iso(now)}, reason={body.override_reason[:120]}",
            )
        audit(db, user, f"Published boundary v{bv.version_no} for zone {z.name}")
        db.commit()
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise HTTPException(500, "Failed to publish zone boundary. Existing published version was preserved.")

    db.expire(bv)
    return _version_summary(db.get(ZoneBoundaryVersion, vid))


@router.post("/zones/{zid}/boundaries/{vid}/rollback", status_code=201, summary="Create a new draft from a historical boundary version (Super Admin)")
def rollback_boundary(zid: int, vid: int, user: User = Depends(superadmin), db: Session = Depends(get_db)):
    old = db.get(ZoneBoundaryVersion, vid)
    if not old or old.zone_id != zid:
        raise HTTPException(404, "Historical boundary version not found.")
    z = db.get(Zone, zid)
    next_ver = (db.scalar(select(func.max(ZoneBoundaryVersion.version_no)).where(ZoneBoundaryVersion.zone_id == zid)) or 0) + 1
    now = S.now()
    new_bv = ZoneBoundaryVersion(
        zone_id=zid,
        version_no=next_ver,
        status="draft",
        validation_geojson=old.validation_geojson,
        display_geojson=old.display_geojson,
        ward_codes=old.ward_codes,
        source_type=old.source_type,
        lock_version=1,
        created_by=user.id,
        created_at=now,
    )
    db.add(new_bv)
    db.flush()
    audit(db, user, f"Rolled back zone {z.name} from v{old.version_no} into new draft v{new_bv.version_no}")
    db.commit()
    return _version_summary(new_bv, include_geojson=True)


# ---------------------------------------------------------------- GIS Dataset Endpoints

@router.get("/gis/datasets", summary="List available GIS ward datasets (Super Admin)")
def list_gis_datasets(user: User = Depends(superadmin)):
    out = []
    if LOCAL_GIS_PATH.exists():
        fc = json.loads(LOCAL_GIS_PATH.read_text(encoding="utf-8"))
        out.append({
            "id": "local_bbmp_243",
            "label": "KSRSAC BBMP 243-Ward Delimitation (2022, Provisional)",
            "source_type": "local",
            "is_provisional": True,
            "ward_count": len(fc.get("features") or []),
        })
    if GIS_UPLOAD_DIR.exists():
        for mp in sorted(GIS_UPLOAD_DIR.glob("*.meta.json")):
            out.append(json.loads(mp.read_text(encoding="utf-8")))
    return out


@router.post("/gis/datasets/upload", status_code=201, summary="Upload a new GIS ward GeoJSON dataset (Super Admin)")
async def upload_gis_dataset(
    file: UploadFile = File(...),
    label: str = Q("", max_length=120),
    user: User = Depends(superadmin),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    if len(raw) > GIS_MAX_BYTES:
        raise HTTPException(413, "GIS dataset exceeds 25 MB limit.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception:
        raise HTTPException(400, "Uploaded file must be valid UTF-8 GeoJSON.")
    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise HTTPException(422, "GIS dataset must be a GeoJSON FeatureCollection.")
    feats = payload.get("features") or []
    if not feats or len(feats) > 2000:
        raise HTTPException(422, "FeatureCollection must contain between 1 and 2000 features.")
    for idx, feat in enumerate(feats):
        try:
            ZG.validate_geometry(feat.get("geometry"))
        except ZG.GeoValidationError as e:
            raise HTTPException(422, f"Invalid geometry at feature {idx}: {e}")

    GIS_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ds_id = f"gis_{uuid.uuid4().hex[:10]}"
    meta = {
        "id": ds_id,
        "label": label.strip() or (file.filename or ds_id),
        "source_type": "uploaded",
        "is_provisional": True,
        "ward_count": len(feats),
        "uploaded_by": user.id,
        "uploaded_at": _iso(S.now()),
    }
    (GIS_UPLOAD_DIR / f"{ds_id}.geojson").write_bytes(raw)
    (GIS_UPLOAD_DIR / f"{ds_id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    audit(db, user, f"Uploaded GIS dataset {meta['label']} ({ds_id}, {len(feats)} wards)")
    db.commit()
    return meta


@router.get("/gis/wards", summary="List wards in a GIS dataset (Super Admin)")
def list_gis_wards(
    dataset_id: str = Q("local_bbmp_243"),
    q: str = Q(""),
    include_geometry: bool = Q(False),
    limit: int = Q(100, ge=1, le=500),
    offset: int = Q(0, ge=0),
    user: User = Depends(superadmin),
):
    geo_path, meta = _gis_dataset_path(dataset_id)
    fc = json.loads(geo_path.read_text(encoding="utf-8"))
    ql = q.strip().lower()
    items = []
    for idx, feat in enumerate(fc.get("features") or []):
        code, name = _ward_props(feat, idx)
        if ql and ql not in code.lower() and ql not in name.lower():
            continue
        row = {"code": code, "name": name}
        if include_geometry:
            row["geometry"] = feat.get("geometry")
        items.append(row)
    return {
        "dataset": meta,
        "total": len(items),
        "limit": limit,
        "offset": offset,
        "items": items[offset: offset + limit],
    }
