import uuid
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.api.reports import serialize_found_report_public
from app.core.config import get_settings
from app.core.database import get_db
from app.fraud.engine import evaluate_claim_fraud_risk
from app.models.auth_models import CustodianAssignment, User
from app.models.domain_models import (
    ClaimEvidence,
    FoundReport,
    FraudAssessment,
    ItemImage,
    LostReport,
    OwnershipClaim,
    PrivateItemEvidence,
    VerificationAttempt,
)
from app.schemas.schemas import (
    ClaimAdditionalEvidenceRequest,
    ClaimResponse,
    ClaimSubmitRequest,
    FraudAssessmentResponse,
)
from app.security.auth import (
    create_notification,
    ensure_campus_access,
    get_current_user,
    get_custodian_campus_ids,
    get_user_role_names,
    record_audit_log,
)
from app.security.crypto import encrypt_json_payload, sha256_hex
from app.security.rate_limit import rate_limiter
from app.security.storage import build_expiring_file_url, save_private_object
from app.verification.service import (
    GENERIC_VERIFICATION_PROMPTS,
    compare_claimant_answers_against_hidden_evidence,
    decrypt_private_evidence,
)
from app.vision.processor import validate_and_process_image


router = APIRouter(tags=["claims", "verification", "fraud-assessments"])


def _serialize_claim_for_claimant(db: Session, claim: OwnershipClaim) -> ClaimResponse:
    found = db.get(FoundReport, claim.found_report_id)
    # Note: Do NOT expose internal fraud score or comparison scores to claimants
    return ClaimResponse(
        id=claim.id,
        match_id=claim.match_id,
        lost_report_id=claim.lost_report_id,
        found_report_id=claim.found_report_id,
        claimant_user_id=claim.claimant_user_id,
        status=claim.status,
        decision_reason=claim.decision_reason,
        additional_info_prompt=claim.additional_info_prompt,
        reviewed_at=claim.reviewed_at,
        created_at=claim.created_at,
        updated_at=claim.updated_at,
        found_summary=serialize_found_report_public(db, found) if found else None,
        risk_level=None,
    )


@router.get("/verification/prompts")
def get_verification_prompts(user: User = Depends(get_current_user)):
    return {"prompts": GENERIC_VERIFICATION_PROMPTS}


@router.post("/claims", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
def submit_claim(
    payload: ClaimSubmitRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"claim_submit:{user.id}", limit=10, window_seconds=300)
    settings = get_settings()

    found = db.get(FoundReport, payload.found_report_id)
    if not found:
        raise HTTPException(status_code=404, detail="Found item not found.")
    if found.custody_status in ("returned", "withdrawn", "reserved_for_approved_claimant"):
        raise HTTPException(status_code=400, detail="This item is no longer open for new ownership claims.")

    if payload.lost_report_id:
        lost = db.get(LostReport, payload.lost_report_id)
        if not lost or lost.user_id != user.id:
            raise HTTPException(status_code=403, detail="Referenced lost report does not belong to you.")

    # Enforce attempt limits per user per found item to block brute-force guessing
    existing_count = db.scalar(
        select(func.count(OwnershipClaim.id)).where(
            OwnershipClaim.found_report_id == found.id,
            OwnershipClaim.claimant_user_id == user.id,
        )
    ) or 0
    if existing_count >= settings.CLAIM_MAX_ATTEMPTS_PER_MATCH:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum ownership claim attempts reached for this item.",
        )

    active_own_claim = db.scalar(
        select(OwnershipClaim).where(
            OwnershipClaim.found_report_id == found.id,
            OwnershipClaim.claimant_user_id == user.id,
            OwnershipClaim.status.in_(["pending_review", "additional_evidence_requested", "approved"]),
        )
    )
    if active_own_claim:
        raise HTTPException(status_code=409, detail="You already have an active claim for this item.")

    claim = OwnershipClaim(
        match_id=payload.match_id,
        lost_report_id=payload.lost_report_id,
        found_report_id=found.id,
        claimant_user_id=user.id,
        status="pending_review",
        is_demo=user.is_demo or found.is_demo,
    )
    db.add(claim)
    db.flush()

    if found.custody_status in ("reported", "awaiting_custody", "in_custodian_possession"):
        found.custody_status = "claim_under_review"

    cleaned_answers = {str(k): str(v).strip() for k, v in payload.answers.items() if str(v).strip()}
    if not cleaned_answers:
        raise HTTPException(status_code=422, detail="At least one verification detail is required.")

    # Compute internal comparison score ONLY for custodian review (never returned to claimant)
    hidden_row = db.scalar(select(PrivateItemEvidence).where(PrivateItemEvidence.found_report_id == found.id))
    comp_score = None
    comp_notes = "No concealed characteristics recorded by finder; manual custodian review required."
    if hidden_row:
        hidden_dict = decrypt_private_evidence(hidden_row.encrypted_payload)
        comp_score, comp_notes = compare_claimant_answers_against_hidden_evidence(cleaned_answers, hidden_dict)

    db.add(
        VerificationAttempt(
            claim_id=claim.id,
            user_id=user.id,
            attempt_number=1,
            encrypted_answers=encrypt_json_payload(cleaned_answers),
            comparison_score_internal=comp_score,
            comparison_notes_internal=comp_notes,
        )
    )
    answers_digest = sha256_hex("|".join(f"{k}:{v.lower()}" for k, v in sorted(cleaned_answers.items())))
    db.add(
        ClaimEvidence(
            claim_id=claim.id,
            uploader_user_id=user.id,
            evidence_type="questionnaire_answers",
            encrypted_content=encrypt_json_payload(cleaned_answers),
            sha256_digest=answers_digest,
        )
    )
    db.flush()

    evaluate_claim_fraud_risk(db, claim, evidence_hashes=[answers_digest])

    create_notification(
        db,
        user_id=user.id,
        event_type="claim_submitted",
        title="Ownership Claim Submitted",
        message=f"Your private ownership verification for '{found.item_name}' is queued for custodian review.",
        link_url="/my-claims",
    )

    # Notify campus custodians
    custodian_ids = db.scalars(
        select(CustodianAssignment.user_id).where(
            CustodianAssignment.campus_id == found.campus_id,
            CustodianAssignment.is_active.is_(True),
        )
    ).all()
    for cid in custodian_ids:
        create_notification(
            db,
            user_id=cid,
            event_type="new_claim_for_review",
            title="New Ownership Claim Pending Review",
            message=f"A claim was submitted for '{found.item_name}' at {found.desk_location}.",
            link_url=f"/custodian/claims/{claim.id}",
        )

    record_audit_log(
        db,
        actor_user_id=user.id,
        action="claim_submitted",
        resource_type="ownership_claim",
        resource_id=str(claim.id),
        campus_id=found.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(claim)
    return _serialize_claim_for_claimant(db, claim)


@router.get("/claims/mine", response_model=list[ClaimResponse])
def list_my_claims(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(OwnershipClaim)
        .where(OwnershipClaim.claimant_user_id == user.id)
        .order_by(OwnershipClaim.created_at.desc())
    ).all()
    return [_serialize_claim_for_claimant(db, c) for c in rows]


@router.post("/claims/{claim_id}/additional-evidence", response_model=ClaimResponse)
def submit_additional_evidence(
    claim_id: uuid.UUID,
    payload: ClaimAdditionalEvidenceRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = db.get(OwnershipClaim, claim_id)
    if not claim or claim.claimant_user_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this claim.")
    if claim.status not in ("pending_review", "additional_evidence_requested"):
        raise HTTPException(status_code=400, detail="Additional evidence cannot be added in the current claim state.")

    attempt_count = db.scalar(
        select(func.count(VerificationAttempt.id)).where(VerificationAttempt.claim_id == claim.id)
    ) or 0
    if attempt_count >= 4:
        raise HTTPException(status_code=429, detail="Maximum verification attempts reached for this claim.")

    cleaned = {str(k): str(v).strip() for k, v in payload.answers.items() if str(v).strip()}
    found = db.get(FoundReport, claim.found_report_id)
    hidden_row = db.scalar(select(PrivateItemEvidence).where(PrivateItemEvidence.found_report_id == claim.found_report_id))
    comp_score = None
    comp_notes = "No concealed characteristics recorded; manual review."
    if hidden_row:
        hidden_dict = decrypt_private_evidence(hidden_row.encrypted_payload)
        comp_score, comp_notes = compare_claimant_answers_against_hidden_evidence(cleaned, hidden_dict)

    db.add(
        VerificationAttempt(
            claim_id=claim.id,
            user_id=user.id,
            attempt_number=attempt_count + 1,
            encrypted_answers=encrypt_json_payload(cleaned),
            comparison_score_internal=comp_score,
            comparison_notes_internal=comp_notes,
        )
    )
    digest = sha256_hex("|".join(f"{k}:{v.lower()}" for k, v in sorted(cleaned.items())))
    db.add(
        ClaimEvidence(
            claim_id=claim.id,
            uploader_user_id=user.id,
            evidence_type="additional_answers",
            encrypted_content=encrypt_json_payload(cleaned),
            sha256_digest=digest,
        )
    )
    claim.status = "pending_review"
    db.flush()
    evaluate_claim_fraud_risk(db, claim, evidence_hashes=[digest])
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="claim_additional_evidence_submitted",
        resource_type="ownership_claim",
        resource_id=str(claim.id),
        campus_id=found.campus_id if found else None,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(claim)
    return _serialize_claim_for_claimant(db, claim)


@router.post("/claims/{claim_id}/evidence-image")
async def upload_claim_evidence_image(
    claim_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = db.get(OwnershipClaim, claim_id)
    if not claim or claim.claimant_user_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to upload evidence to this claim.")
    if claim.status not in ("pending_review", "additional_evidence_requested"):
        raise HTTPException(status_code=400, detail="Evidence upload is closed for this claim.")

    raw = await file.read()
    try:
        processed = validate_and_process_image(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    storage_key = save_private_object(processed.sanitized_bytes, processed.extension, prefix="claim_evidence")
    img = ItemImage(
        claim_id=claim.id,
        storage_key=storage_key,
        mime_type=processed.mime_type,
        file_size_bytes=len(processed.sanitized_bytes),
        width=processed.width,
        height=processed.height,
        phash=processed.phash,
        dhash=processed.dhash,
        histogram_json=processed.histogram,
        sha256_digest=processed.sha256_digest,
        is_private=True,
        uploaded_by=user.id,
    )
    db.add(img)
    db.flush()

    db.add(
        ClaimEvidence(
            claim_id=claim.id,
            uploader_user_id=user.id,
            evidence_type="private_image",
            encrypted_content=encrypt_json_payload({"image_id": str(img.id)}),
            image_id=img.id,
            sha256_digest=processed.sha256_digest,
        )
    )
    db.flush()
    evaluate_claim_fraud_risk(db, claim, evidence_hashes=[processed.sha256_digest])
    db.commit()
    return {
        "message": "Private evidence image stored securely.",
        "image_url": build_expiring_file_url(str(img.id)),
    }


@router.get("/fraud-assessments", response_model=list[FraudAssessmentResponse])
def list_fraud_assessments(
    risk_level: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Only authorized custodians and administrators can view fraud risk assessments.")

    stmt = (
        select(FraudAssessment)
        .join(OwnershipClaim, FraudAssessment.claim_id == OwnershipClaim.id)
        .join(FoundReport, OwnershipClaim.found_report_id == FoundReport.id)
    )
    if "admin" not in roles:
        campuses = get_custodian_campus_ids(db, user.id)
        stmt = stmt.where(FoundReport.campus_id.in_(campuses))
    if risk_level:
        stmt = stmt.where(FraudAssessment.risk_level == risk_level)

    return db.scalars(stmt.order_by(FraudAssessment.risk_score.desc(), FraudAssessment.assessed_at.desc())).all()


@router.get("/fraud-assessments/{claim_id}", response_model=FraudAssessmentResponse)
def get_fraud_assessment_for_claim(
    claim_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Unauthorized.")
    claim = db.get(OwnershipClaim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")
    found = db.get(FoundReport, claim.found_report_id)
    if found:
        ensure_campus_access(db, user, found.campus_id, request)
    fa = db.scalar(select(FraudAssessment).where(FraudAssessment.claim_id == claim_id))
    if not fa:
        raise HTTPException(status_code=404, detail="Fraud assessment not found.")
    return fa
