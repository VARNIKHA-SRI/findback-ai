import time
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.matching.engine import ITEM_CATEGORIES, recompute_matches_for_found_report, recompute_matches_for_lost_report
from app.models.auth_models import Campus, LocationZone, User
from app.models.domain_models import FoundReport, ItemImage, LostReport, OwnershipClaim, PrivateItemEvidence
from app.schemas.schemas import (
    FoundReportCreate,
    FoundReportPublicResponse,
    FoundReportUpdate,
    LostReportCreate,
    LostReportResponse,
    LostReportUpdate,
)
from app.security.auth import (
    create_notification,
    get_current_user,
    get_custodian_campus_ids,
    get_user_role_names,
    record_audit_log,
    record_security_event,
)
from app.security.crypto import verify_file_signature
from app.security.rate_limit import get_client_ip, rate_limiter
from app.security.storage import build_expiring_file_url, read_private_object, save_private_object
from app.verification.service import encrypt_private_evidence
from app.vision.processor import validate_and_process_image


router = APIRouter(tags=["lost-reports", "found-reports", "files"])


def _validate_category(cat: str) -> str:
    norm = cat.strip().lower().replace(" ", "_")
    if norm not in ITEM_CATEGORIES:
        raise HTTPException(status_code=422, detail=f"Invalid category. Allowed: {', '.join(ITEM_CATEGORIES)}")
    return norm


def _serialize_lost_report(db: Session, report: LostReport) -> LostReportResponse:
    campus = db.get(Campus, report.campus_id)
    zone = db.get(LocationZone, report.zone_id)
    img = db.scalar(select(ItemImage).where(ItemImage.lost_report_id == report.id, ItemImage.is_private.is_(False)))
    priv = db.scalar(select(PrivateItemEvidence).where(PrivateItemEvidence.lost_report_id == report.id))
    return LostReportResponse(
        id=report.id,
        user_id=report.user_id,
        campus_id=report.campus_id,
        zone_id=report.zone_id,
        campus_name=campus.name if campus else None,
        zone_name=zone.name if zone else None,
        category=report.category,
        item_name=report.item_name,
        public_description=report.public_description,
        colour=report.colour,
        brand=report.brand,
        approx_lost_at=report.approx_lost_at,
        contact_preference=report.contact_preference,
        status=report.status,
        is_demo=report.is_demo,
        image_url=build_expiring_file_url(str(img.id)) if img else None,
        has_private_details=priv is not None,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


def serialize_found_report_public(db: Session, report: FoundReport) -> FoundReportPublicResponse:
    """Strictly public-safe serialization — NEVER includes private_item_evidence."""
    campus = db.get(Campus, report.campus_id)
    zone = db.get(LocationZone, report.zone_id)
    img = db.scalar(select(ItemImage).where(ItemImage.found_report_id == report.id, ItemImage.is_private.is_(False)))
    return FoundReportPublicResponse(
        id=report.id,
        reporter_user_id=report.reporter_user_id,
        campus_id=report.campus_id,
        zone_id=report.zone_id,
        campus_name=campus.name if campus else None,
        zone_name=zone.name if zone else None,
        category=report.category,
        item_name=report.item_name,
        public_description=report.public_description,
        colour=report.colour,
        brand=report.brand,
        approx_found_at=report.approx_found_at,
        custody_status=report.custody_status,
        desk_location=report.desk_location,
        is_demo=report.is_demo,
        image_url=build_expiring_file_url(str(img.id)) if img else None,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


# --- Lost Reports ---
@router.post("/lost-reports", response_model=LostReportResponse, status_code=status.HTTP_201_CREATED)
def create_lost_report(
    payload: LostReportCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"lost_create:{user.id}", limit=20, window_seconds=300)
    if not payload.consent_given:
        raise HTTPException(status_code=422, detail="Consent for data processing is required.")

    zone = db.get(LocationZone, payload.zone_id)
    if not zone or zone.campus_id != payload.campus_id:
        raise HTTPException(status_code=422, detail="Selected location zone does not belong to the chosen campus.")

    category = _validate_category(payload.category)
    report = LostReport(
        user_id=user.id,
        campus_id=payload.campus_id,
        zone_id=payload.zone_id,
        category=category,
        item_name=payload.item_name.strip(),
        public_description=payload.public_description.strip(),
        colour=payload.colour.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        approx_lost_at=payload.approx_lost_at,
        approx_lat=payload.approx_lat,
        approx_lng=payload.approx_lng,
        contact_preference=payload.contact_preference,
        consent_given=payload.consent_given,
        status="active",
        is_demo=user.is_demo,
    )
    db.add(report)
    db.flush()

    if payload.private_identifying_details and payload.private_identifying_details.strip():
        enc, s_hash = encrypt_private_evidence({"owner_private_notes": payload.private_identifying_details.strip()})
        db.add(
            PrivateItemEvidence(
                lost_report_id=report.id,
                encrypted_payload=enc,
                evidence_summary_hash=s_hash,
                created_by=user.id,
            )
        )

    matches = recompute_matches_for_lost_report(db, report.id)
    strong_or_potential = [m for m in matches if m.overall_score >= 65.0]
    if strong_or_potential:
        report.status = "matched"
        create_notification(
            db,
            user_id=user.id,
            event_type="match_discovered",
            title="Potential Matches Discovered",
            message=f"{len(strong_or_potential)} potential match(es) found for your lost report '{report.item_name}'.",
            link_url=f"/matches?lost_report_id={report.id}",
        )
    else:
        create_notification(
            db,
            user_id=user.id,
            event_type="report_created",
            title="Lost Report Registered",
            message=f"Your lost report for '{report.item_name}' is active and continuously monitored for matches.",
            link_url="/my-reports",
        )

    record_audit_log(
        db,
        actor_user_id=user.id,
        action="lost_report_created",
        resource_type="lost_report",
        resource_id=str(report.id),
        campus_id=report.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(report)
    return _serialize_lost_report(db, report)


@router.get("/lost-reports", response_model=list[LostReportResponse])
def list_lost_reports(
    mine_only: bool = Query(default=True),
    status_filter: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    stmt = select(LostReport)
    if mine_only or not roles.intersection({"custodian", "admin"}):
        stmt = stmt.where(LostReport.user_id == user.id)
    elif "custodian" in roles and "admin" not in roles:
        campuses = get_custodian_campus_ids(db, user.id)
        stmt = stmt.where(LostReport.campus_id.in_(campuses))

    if status_filter:
        stmt = stmt.where(LostReport.status == status_filter)
    rows = db.scalars(stmt.order_by(LostReport.created_at.desc()).offset(offset).limit(limit)).all()
    return [_serialize_lost_report(db, r) for r in rows]


@router.get("/lost-reports/{report_id}", response_model=LostReportResponse)
def get_lost_report(
    report_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(LostReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Lost report not found.")
    roles = set(get_user_role_names(user))
    if report.user_id != user.id and "admin" not in roles:
        if "custodian" in roles and report.campus_id in get_custodian_campus_ids(db, user.id):
            pass
        else:
            record_security_event(
                db,
                event_type="unauthorized_lost_report_access",
                severity="warning",
                user_id=user.id,
                ip_address=get_client_ip(request),
                details={"lost_report_id": str(report_id)},
            )
            db.commit()
            raise HTTPException(status_code=403, detail="Not authorized to view this lost report.")
    return _serialize_lost_report(db, report)


@router.patch("/lost-reports/{report_id}", response_model=LostReportResponse)
def update_lost_report(
    report_id: uuid.UUID,
    payload: LostReportUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(LostReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Lost report not found.")
    if report.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own lost reports.")
    if report.status in ("recovered", "withdrawn"):
        raise HTTPException(status_code=400, detail="Closed lost reports cannot be edited.")

    if payload.zone_id is not None:
        zone = db.get(LocationZone, payload.zone_id)
        if not zone or zone.campus_id != report.campus_id:
            raise HTTPException(status_code=422, detail="Invalid zone for this campus.")
        report.zone_id = payload.zone_id
    if payload.category is not None:
        report.category = _validate_category(payload.category)
    if payload.item_name is not None:
        report.item_name = payload.item_name.strip()
    if payload.public_description is not None:
        report.public_description = payload.public_description.strip()
    if payload.colour is not None:
        report.colour = payload.colour.strip()
    if payload.brand is not None:
        report.brand = payload.brand.strip() or None
    if payload.approx_lost_at is not None:
        report.approx_lost_at = payload.approx_lost_at
    if payload.status is not None:
        report.status = payload.status

    if payload.private_identifying_details is not None:
        priv = db.scalar(select(PrivateItemEvidence).where(PrivateItemEvidence.lost_report_id == report.id))
        enc, s_hash = encrypt_private_evidence({"owner_private_notes": payload.private_identifying_details.strip()})
        if priv:
            priv.encrypted_payload = enc
            priv.evidence_summary_hash = s_hash
        else:
            db.add(
                PrivateItemEvidence(
                    lost_report_id=report.id,
                    encrypted_payload=enc,
                    evidence_summary_hash=s_hash,
                    created_by=user.id,
                )
            )

    db.flush()
    if report.status in ("active", "matched"):
        recompute_matches_for_lost_report(db, report.id)

    record_audit_log(
        db,
        actor_user_id=user.id,
        action="lost_report_updated",
        resource_type="lost_report",
        resource_id=str(report.id),
        campus_id=report.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(report)
    return _serialize_lost_report(db, report)


@router.post("/lost-reports/{report_id}/image", response_model=LostReportResponse)
async def upload_lost_report_image(
    report_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(LostReport, report_id)
    if not report or report.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to upload image for this report.")

    raw = await file.read()
    try:
        processed = validate_and_process_image(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    storage_key = save_private_object(processed.sanitized_bytes, processed.extension, prefix="lost")
    existing_img = db.scalar(select(ItemImage).where(ItemImage.lost_report_id == report.id, ItemImage.is_private.is_(False)))
    if existing_img:
        existing_img.storage_key = storage_key
        existing_img.mime_type = processed.mime_type
        existing_img.file_size_bytes = len(processed.sanitized_bytes)
        existing_img.width = processed.width
        existing_img.height = processed.height
        existing_img.phash = processed.phash
        existing_img.dhash = processed.dhash
        existing_img.histogram_json = processed.histogram
        existing_img.sha256_digest = processed.sha256_digest
    else:
        db.add(
            ItemImage(
                lost_report_id=report.id,
                storage_key=storage_key,
                mime_type=processed.mime_type,
                file_size_bytes=len(processed.sanitized_bytes),
                width=processed.width,
                height=processed.height,
                phash=processed.phash,
                dhash=processed.dhash,
                histogram_json=processed.histogram,
                sha256_digest=processed.sha256_digest,
                is_private=False,
                uploaded_by=user.id,
            )
        )
    db.flush()
    recompute_matches_for_lost_report(db, report.id)
    db.commit()
    return _serialize_lost_report(db, report)


# --- Found Reports ---
@router.post("/found-reports", response_model=FoundReportPublicResponse, status_code=status.HTTP_201_CREATED)
def create_found_report(
    payload: FoundReportCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"found_create:{user.id}", limit=20, window_seconds=300)
    zone = db.get(LocationZone, payload.zone_id)
    if not zone or zone.campus_id != payload.campus_id:
        raise HTTPException(status_code=422, detail="Selected location zone does not belong to the chosen campus.")

    category = _validate_category(payload.category)
    roles = set(get_user_role_names(user))
    is_campus_custodian = "custodian" in roles and payload.campus_id in get_custodian_campus_ids(db, user.id)
    initial_custody = "in_custodian_possession" if (is_campus_custodian or "admin" in roles) else "reported"

    report = FoundReport(
        reporter_user_id=user.id,
        campus_id=payload.campus_id,
        zone_id=payload.zone_id,
        category=category,
        item_name=payload.item_name.strip(),
        public_description=payload.public_description.strip(),
        colour=payload.colour.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        approx_found_at=payload.approx_found_at,
        approx_lat=payload.approx_lat,
        approx_lng=payload.approx_lng,
        custody_status=initial_custody,
        desk_location=payload.desk_location.strip() or zone.custody_desk_name,
        is_demo=user.is_demo,
    )
    db.add(report)
    db.flush()

    if payload.private_distinguishing_details:
        enc, s_hash = encrypt_private_evidence(payload.private_distinguishing_details)
        db.add(
            PrivateItemEvidence(
                found_report_id=report.id,
                encrypted_payload=enc,
                evidence_summary_hash=s_hash,
                created_by=user.id,
            )
        )

    matches = recompute_matches_for_found_report(db, report.id)
    for m in matches:
        if m.overall_score >= 65.0:
            lost = db.get(LostReport, m.lost_report_id)
            if lost:
                lost.status = "matched"
                create_notification(
                    db,
                    user_id=lost.user_id,
                    event_type="match_discovered",
                    title="New Potential Match Found",
                    message=f"A found item '{report.item_name}' matched your lost report '{lost.item_name}' ({m.overall_score:.0f}%).",
                    link_url=f"/matches/{m.id}",
                )

    create_notification(
        db,
        user_id=user.id,
        event_type="report_created",
        title="Found Item Report Submitted",
        message=f"Thank you for reporting '{report.item_name}'. Please hand it over to {report.desk_location} if not already in custody.",
        link_url="/my-reports",
    )

    record_audit_log(
        db,
        actor_user_id=user.id,
        action="found_report_created",
        resource_type="found_report",
        resource_id=str(report.id),
        campus_id=report.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(report)
    return serialize_found_report_public(db, report)


@router.get("/found-reports", response_model=list[FoundReportPublicResponse])
def list_found_reports(
    mine_only: bool = Query(default=False),
    campus_id: uuid.UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    custody_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(FoundReport)
    if mine_only:
        stmt = stmt.where(FoundReport.reporter_user_id == user.id)
    if campus_id:
        stmt = stmt.where(FoundReport.campus_id == campus_id)
    if category:
        stmt = stmt.where(FoundReport.category == category)
    if custody_status:
        stmt = stmt.where(FoundReport.custody_status == custody_status)
    rows = db.scalars(stmt.order_by(FoundReport.created_at.desc()).offset(offset).limit(limit)).all()
    return [serialize_found_report_public(db, r) for r in rows]


@router.patch("/found-reports/{report_id}", response_model=FoundReportPublicResponse)
def update_found_report(
    report_id: uuid.UUID,
    payload: FoundReportUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(FoundReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Found report not found.")
    roles = set(get_user_role_names(user))
    is_campus_custodian = "custodian" in roles and report.campus_id in get_custodian_campus_ids(db, user.id)
    if report.reporter_user_id != user.id and not is_campus_custodian and "admin" not in roles:
        raise HTTPException(status_code=403, detail="Not authorized to update this found report.")

    if payload.zone_id is not None:
        zone = db.get(LocationZone, payload.zone_id)
        if not zone or zone.campus_id != report.campus_id:
            raise HTTPException(status_code=422, detail="Invalid zone.")
        report.zone_id = payload.zone_id
    if payload.category is not None:
        report.category = _validate_category(payload.category)
    if payload.item_name is not None:
        report.item_name = payload.item_name.strip()
    if payload.public_description is not None:
        report.public_description = payload.public_description.strip()
    if payload.colour is not None:
        report.colour = payload.colour.strip()
    if payload.brand is not None:
        report.brand = payload.brand.strip() or None
    if payload.desk_location is not None:
        report.desk_location = payload.desk_location.strip()

    db.flush()
    recompute_matches_for_found_report(db, report.id)
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="found_report_updated",
        resource_type="found_report",
        resource_id=str(report.id),
        campus_id=report.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    return serialize_found_report_public(db, report)


@router.post("/found-reports/{report_id}/image", response_model=FoundReportPublicResponse)
async def upload_found_report_image(
    report_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(FoundReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Found report not found.")
    roles = set(get_user_role_names(user))
    is_campus_custodian = "custodian" in roles and report.campus_id in get_custodian_campus_ids(db, user.id)
    if report.reporter_user_id != user.id and not is_campus_custodian and "admin" not in roles:
        raise HTTPException(status_code=403, detail="Not authorized to upload image for this found report.")

    raw = await file.read()
    try:
        processed = validate_and_process_image(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    storage_key = save_private_object(processed.sanitized_bytes, processed.extension, prefix="found")
    existing_img = db.scalar(select(ItemImage).where(ItemImage.found_report_id == report.id, ItemImage.is_private.is_(False)))
    if existing_img:
        existing_img.storage_key = storage_key
        existing_img.mime_type = processed.mime_type
        existing_img.file_size_bytes = len(processed.sanitized_bytes)
        existing_img.width = processed.width
        existing_img.height = processed.height
        existing_img.phash = processed.phash
        existing_img.dhash = processed.dhash
        existing_img.histogram_json = processed.histogram
        existing_img.sha256_digest = processed.sha256_digest
    else:
        db.add(
            ItemImage(
                found_report_id=report.id,
                storage_key=storage_key,
                mime_type=processed.mime_type,
                file_size_bytes=len(processed.sanitized_bytes),
                width=processed.width,
                height=processed.height,
                phash=processed.phash,
                dhash=processed.dhash,
                histogram_json=processed.histogram,
                sha256_digest=processed.sha256_digest,
                is_private=False,
                uploaded_by=user.id,
            )
        )
    db.flush()
    recompute_matches_for_found_report(db, report.id)
    db.commit()
    return serialize_found_report_public(db, report)


# --- Expiring Authorized Private File Download ---
@router.get("/files/{file_id}")
def download_authorized_file(
    file_id: uuid.UUID,
    expires: int = Query(...),
    sig: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_file_signature(str(file_id), expires, sig, int(time.time())):
        raise HTTPException(status_code=403, detail="File download link has expired or signature is invalid.")

    img = db.get(ItemImage, file_id)
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")

    # Private claim evidence images require uploader, campus custodian, or admin authorization
    if img.is_private:
        roles = set(get_user_role_names(user))
        allowed = img.uploaded_by == user.id or "admin" in roles
        if not allowed and "custodian" in roles and img.claim_id:
            claim = db.get(OwnershipClaim, img.claim_id)
            if claim:
                found = db.get(FoundReport, claim.found_report_id)
                if found and found.campus_id in get_custodian_campus_ids(db, user.id):
                    allowed = True
        if not allowed:
            raise HTTPException(status_code=403, detail="Not authorized to access private evidence file.")

    try:
        data = read_private_object(img.storage_key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="File missing from storage.") from exc

    return Response(
        content=data,
        media_type=img.mime_type,
        headers={"Cache-Control": "private, max-age=120", "X-Content-Type-Options": "nosniff"},
    )
