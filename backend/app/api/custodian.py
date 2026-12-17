import base64
from datetime import datetime, timedelta, timezone
import io
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Request
import qrcode
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.reports import serialize_found_report_public
from app.core.config import get_settings
from app.core.database import get_db
from app.models.audit_models import CustodyRecord, HandoverEvent, HandoverToken
from app.models.auth_models import User
from app.models.domain_models import (
    FoundReport,
    FraudAssessment,
    ItemImage,
    LostReport,
    OwnershipClaim,
    PrivateItemEvidence,
    VerificationAttempt,
)
from app.schemas.schemas import (
    ClaimDecisionRequest,
    ClaimResponse,
    CustodianClaimDetailResponse,
    FraudAssessmentResponse,
    HandoverTokenResponse,
    HandoverVerifyRequest,
)
from app.security.auth import (
    create_notification,
    ensure_campus_access,
    get_current_user,
    get_custodian_campus_ids,
    get_user_role_names,
    record_audit_log,
    record_security_event,
)
from app.security.crypto import (
    decrypt_json_payload,
    generate_secure_token,
    generate_short_handover_code,
    hash_token,
    sha256_hex,
)
from app.security.rate_limit import rate_limiter
from app.security.storage import build_expiring_file_url
from app.verification.service import decrypt_private_evidence


router = APIRouter(tags=["custodian", "handover"])


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _append_handover_event(
    db: Session,
    handover_token_id: uuid.UUID | None,
    claim_id: uuid.UUID,
    found_report_id: uuid.UUID,
    custodian_user_id: uuid.UUID,
    event_type: str,
    success: bool,
    reason: str,
) -> HandoverEvent:
    last_event = db.scalar(select(HandoverEvent).order_by(HandoverEvent.created_at.desc()).limit(1))
    prev_hash = last_event.event_hash if last_event else ("0" * 64)
    ts = datetime.now(timezone.utc)
    payload_str = f"{prev_hash}|{claim_id}|{found_report_id}|{custodian_user_id}|{event_type}|{success}|{reason}|{ts.isoformat()}"
    ev_hash = sha256_hex(payload_str)
    event = HandoverEvent(
        handover_token_id=handover_token_id,
        claim_id=claim_id,
        found_report_id=found_report_id,
        custodian_user_id=custodian_user_id,
        event_type=event_type,
        success=success,
        reason=reason,
        prev_event_hash=prev_hash,
        event_hash=ev_hash,
        created_at=ts,
    )
    db.add(event)
    return event


def _generate_qr_data_url(qr_payload: str) -> str:
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(qr_payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#070B18", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


@router.get("/custodian/inventory")
def get_custodian_inventory(
    custody_status: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Custodian or administrator role required.")

    stmt = select(FoundReport)
    if "admin" not in roles:
        campuses = get_custodian_campus_ids(db, user.id)
        stmt = stmt.where(FoundReport.campus_id.in_(campuses))
    if custody_status:
        stmt = stmt.where(FoundReport.custody_status == custody_status)

    items = db.scalars(stmt.order_by(FoundReport.created_at.desc())).all()
    return [serialize_found_report_public(db, item) for item in items]


@router.post("/custodian/found-items/{found_id}/confirm-custody")
def confirm_physical_custody(
    found_id: uuid.UUID,
    request: Request,
    notes: str = "Physical item received and logged at security desk.",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Custodian or administrator role required.")

    found = db.get(FoundReport, found_id)
    if not found:
        raise HTTPException(status_code=404, detail="Found item not found.")
    ensure_campus_access(db, user, found.campus_id, request)

    if found.custody_status not in ("reported", "awaiting_custody"):
        raise HTTPException(status_code=400, detail=f"Cannot confirm custody from status '{found.custody_status}'.")

    found.custody_status = "in_custodian_possession"
    db.add(
        CustodyRecord(
            found_report_id=found.id,
            custodian_user_id=user.id,
            campus_id=found.campus_id,
            action="confirmed_physical_possession",
            notes=notes,
        )
    )
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="custody_confirmed",
        resource_type="found_report",
        resource_id=str(found.id),
        campus_id=found.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    return serialize_found_report_public(db, found)


@router.get("/custodian/claims", response_model=list[ClaimResponse])
def list_custodian_claims(
    status_filter: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Custodian or administrator role required.")

    stmt = select(OwnershipClaim).join(FoundReport, OwnershipClaim.found_report_id == FoundReport.id)
    if "admin" not in roles:
        campuses = get_custodian_campus_ids(db, user.id)
        stmt = stmt.where(FoundReport.campus_id.in_(campuses))
    if status_filter:
        stmt = stmt.where(OwnershipClaim.status == status_filter)

    claims = db.scalars(stmt.order_by(OwnershipClaim.created_at.desc())).all()
    results: list[ClaimResponse] = []
    for c in claims:
        found = db.get(FoundReport, c.found_report_id)
        fa = db.scalar(select(FraudAssessment).where(FraudAssessment.claim_id == c.id))
        results.append(
            ClaimResponse(
                id=c.id,
                match_id=c.match_id,
                lost_report_id=c.lost_report_id,
                found_report_id=c.found_report_id,
                claimant_user_id=c.claimant_user_id,
                status=c.status,
                decision_reason=c.decision_reason,
                additional_info_prompt=c.additional_info_prompt,
                reviewed_at=c.reviewed_at,
                created_at=c.created_at,
                updated_at=c.updated_at,
                found_summary=serialize_found_report_public(db, found) if found else None,
                risk_level=fa.risk_level if fa else None,
            )
        )
    return results


@router.get("/custodian/claims/{claim_id}", response_model=CustodianClaimDetailResponse)
def get_custodian_claim_detail(
    claim_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Custodian or administrator role required.")

    claim = db.get(OwnershipClaim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")
    found = db.get(FoundReport, claim.found_report_id)
    if not found:
        raise HTTPException(status_code=404, detail="Found report missing.")
    ensure_campus_access(db, user, found.campus_id, request)

    claimant = db.get(User, claim.claimant_user_id)
    hidden_row = db.scalar(select(PrivateItemEvidence).where(PrivateItemEvidence.found_report_id == found.id))
    hidden_evidence = decrypt_private_evidence(hidden_row.encrypted_payload) if hidden_row else {}

    attempts = db.scalars(
        select(VerificationAttempt).where(VerificationAttempt.claim_id == claim.id).order_by(VerificationAttempt.attempt_number)
    ).all()
    private_imgs = db.scalars(
        select(ItemImage).where(ItemImage.claim_id == claim.id, ItemImage.is_private.is_(True))
    ).all()
    img_urls = [build_expiring_file_url(str(im.id)) for im in private_imgs]

    attempts_data = []
    for a in attempts:
        attempts_data.append(
            {
                "attempt_number": a.attempt_number,
                "answers": decrypt_json_payload(a.encrypted_answers),
                "comparison_score_internal": a.comparison_score_internal,
                "comparison_notes_internal": a.comparison_notes_internal,
                "evidence_image_urls": img_urls,
                "created_at": a.created_at.isoformat(),
            }
        )

    fa = db.scalar(select(FraudAssessment).where(FraudAssessment.claim_id == claim.id))
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="custodian_viewed_private_evidence",
        resource_type="ownership_claim",
        resource_id=str(claim.id),
        campus_id=found.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()

    return CustodianClaimDetailResponse(
        claim=ClaimResponse(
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
            found_summary=serialize_found_report_public(db, found),
            risk_level=fa.risk_level if fa else None,
        ),
        claimant_name=claimant.full_name if claimant else "Unknown",
        claimant_email=claimant.email if claimant else "",
        found_item=serialize_found_report_public(db, found),
        hidden_found_evidence=hidden_evidence,
        verification_attempts=attempts_data,
        fraud_assessment=FraudAssessmentResponse.model_validate(fa) if fa else None,
    )


@router.post("/custodian/claims/{claim_id}/decision")
def decide_claim(
    claim_id: uuid.UUID,
    payload: ClaimDecisionRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Custodian or administrator role required.")

    claim = db.get(OwnershipClaim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")
    found = db.get(FoundReport, claim.found_report_id)
    if not found:
        raise HTTPException(status_code=404, detail="Found report missing.")
    ensure_campus_access(db, user, found.campus_id, request)

    if claim.status not in ("pending_review", "additional_evidence_requested"):
        raise HTTPException(status_code=400, detail=f"Claim cannot be decided from status '{claim.status}'.")

    now = datetime.now(timezone.utc)
    claim.reviewer_user_id = user.id
    claim.decision_reason = payload.reason.strip()
    claim.reviewed_at = now

    if payload.decision == "rejected":
        claim.status = "rejected"
        other_active = db.scalar(
            select(OwnershipClaim).where(
                OwnershipClaim.found_report_id == found.id,
                OwnershipClaim.id != claim.id,
                OwnershipClaim.status.in_(["pending_review", "additional_evidence_requested"]),
            )
        )
        if not other_active and found.custody_status == "claim_under_review":
            found.custody_status = "in_custodian_possession"

        create_notification(
            db,
            user_id=claim.claimant_user_id,
            event_type="claim_rejected",
            title="Ownership Claim Not Approved",
            message=f"Your claim for '{found.item_name}' was rejected: {claim.decision_reason}",
            link_url="/my-claims",
        )
        record_audit_log(
            db,
            actor_user_id=user.id,
            action="claim_rejected",
            resource_type="ownership_claim",
            resource_id=str(claim.id),
            campus_id=found.campus_id,
            correlation_id=getattr(request.state, "correlation_id", None),
        )
        db.commit()
        return {"status": claim.status, "message": "Claim rejected."}

    if payload.decision == "additional_evidence_requested":
        claim.status = "additional_evidence_requested"
        claim.additional_info_prompt = (
            payload.additional_info_prompt.strip()
            if payload.additional_info_prompt
            else "Please provide an additional private identifying detail or purchase/ownership proof."
        )
        create_notification(
            db,
            user_id=claim.claimant_user_id,
            event_type="additional_evidence_requested",
            title="Additional Verification Requested",
            message=f"Custodian requested extra verification for '{found.item_name}': {claim.additional_info_prompt}",
            link_url="/my-claims",
        )
        record_audit_log(
            db,
            actor_user_id=user.id,
            action="claim_additional_evidence_requested",
            resource_type="ownership_claim",
            resource_id=str(claim.id),
            campus_id=found.campus_id,
            correlation_id=getattr(request.state, "correlation_id", None),
        )
        db.commit()
        return {"status": claim.status, "message": "Additional evidence requested."}

    # Approval workflow: atomic reservation + single-use token generation
    if found.custody_status in ("returned", "withdrawn", "reserved_for_approved_claimant"):
        raise HTTPException(status_code=409, detail="Found item is already reserved or returned to another claimant.")

    existing_approved = db.scalar(
        select(OwnershipClaim).where(
            OwnershipClaim.found_report_id == found.id,
            OwnershipClaim.status.in_(["approved", "handed_over"]),
            OwnershipClaim.id != claim.id,
        )
    )
    if existing_approved:
        raise HTTPException(status_code=409, detail="Another claim for this item has already been approved.")

    claim.status = "approved"
    found.custody_status = "reserved_for_approved_claimant"

    # Reject competing pending claims gracefully
    competing = db.scalars(
        select(OwnershipClaim).where(
            OwnershipClaim.found_report_id == found.id,
            OwnershipClaim.id != claim.id,
            OwnershipClaim.status.in_(["pending_review", "additional_evidence_requested"]),
        )
    ).all()
    for comp in competing:
        comp.status = "rejected"
        comp.reviewer_user_id = user.id
        comp.reviewed_at = now
        comp.decision_reason = "Another claimant passed physical/private ownership verification."
        create_notification(
            db,
            user_id=comp.claimant_user_id,
            event_type="claim_rejected",
            title="Claim Closed",
            message=f"Your claim for '{found.item_name}' was closed because ownership was verified for another claimant.",
            link_url="/my-claims",
        )

    settings = get_settings()
    raw_token = generate_secure_token(24)
    short_code = generate_short_handover_code()
    expires_at = now + timedelta(minutes=settings.HANDOVER_TOKEN_TTL_MINUTES)

    ht = HandoverToken(
        claim_id=claim.id,
        found_report_id=found.id,
        claimant_user_id=claim.claimant_user_id,
        issued_by_custodian_id=user.id,
        token_digest=hash_token(raw_token),
        short_code_digest=hash_token(short_code),
        custody_location=found.desk_location,
        expires_at=expires_at,
        max_attempts=settings.HANDOVER_MAX_VERIFY_ATTEMPTS,
    )
    db.add(ht)
    db.flush()

    _append_handover_event(
        db,
        handover_token_id=ht.id,
        claim_id=claim.id,
        found_report_id=found.id,
        custodian_user_id=user.id,
        event_type="token_issued",
        success=True,
        reason="Claim approved and single-use expiring handover token issued.",
    )
    create_notification(
        db,
        user_id=claim.claimant_user_id,
        event_type="claim_approved",
        title="Claim Approved — Secure Pickup Ready",
        message=f"Your ownership claim for '{found.item_name}' was approved! Open Secure Pickup to view your single-use QR code.",
        link_url=f"/pickup/{claim.id}",
    )
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="claim_approved",
        resource_type="ownership_claim",
        resource_id=str(claim.id),
        campus_id=found.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Conflicting concurrent approval detected for this found item.",
        ) from exc

    # QR payload contains ONLY the non-PII token and claim ID reference
    qr_payload = f"FINDBACK:PICKUP:{claim.id}:{raw_token}"
    return {
        "status": claim.status,
        "message": "Claim approved and handover token issued.",
        "handover": {
            "claim_id": str(claim.id),
            "found_report_id": str(found.id),
            "custody_location": found.desk_location,
            "expires_at": expires_at.isoformat(),
            "short_code": short_code,
            "raw_token": raw_token,
            "qr_payload": qr_payload,
        },
    }


@router.get("/handover/claim/{claim_id}", response_model=HandoverTokenResponse)
def get_pickup_pass(
    claim_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = db.get(OwnershipClaim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")
    if claim.claimant_user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the approved claimant can access this pickup pass.")
    if claim.status not in ("approved", "handed_over"):
        raise HTTPException(status_code=400, detail="Pickup pass is only available for approved claims.")

    ht = db.scalar(
        select(HandoverToken).where(HandoverToken.claim_id == claim.id).order_by(HandoverToken.created_at.desc())
    )
    if not ht:
        raise HTTPException(status_code=404, detail="Handover token not found.")

    if ht.used_at is not None:
        return HandoverTokenResponse(
            claim_id=claim.id,
            found_report_id=claim.found_report_id,
            custody_location=ht.custody_location,
            expires_at=ht.expires_at,
            is_used=True,
        )

    # Rotate fresh single-use code/token when claimant views pass while still active and unused
    # so the server NEVER needs to store plaintext tokens in the database!
    now = datetime.now(timezone.utc)
    if _ensure_utc(ht.expires_at) <= now or ht.invalidated_at is not None:
        raise HTTPException(status_code=410, detail="Pickup token has expired. Ask a custodian to reissue.")

    raw_token = generate_secure_token(24)
    short_code = generate_short_handover_code()
    ht.token_digest = hash_token(raw_token)
    ht.short_code_digest = hash_token(short_code)
    db.commit()

    qr_payload = f"FINDBACK:PICKUP:{claim.id}:{raw_token}"
    return HandoverTokenResponse(
        claim_id=claim.id,
        found_report_id=claim.found_report_id,
        custody_location=ht.custody_location,
        expires_at=ht.expires_at,
        short_code=short_code,
        qr_payload=qr_payload,
        qr_image_data_url=_generate_qr_data_url(qr_payload),
        is_used=False,
    )


@router.post("/handover/verify")
def verify_handover_and_release(
    payload: HandoverVerifyRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"handover_verify:{user.id}", limit=25, window_seconds=300)
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        record_security_event(
            db,
            event_type="unauthorized_handover_attempt",
            severity="high",
            user_id=user.id,
            details={"code_prefix": payload.code_or_token[:8]},
        )
        db.commit()
        raise HTTPException(status_code=403, detail="Only authorized custodians may verify and complete handovers.")

    raw_input = payload.code_or_token.strip()
    # Accept either raw token, short code (FB-XXXX-XXXX), or full QR payload (FINDBACK:PICKUP:<claim_id>:<token>)
    token_candidate = raw_input
    claim_hint_id: uuid.UUID | None = None
    if raw_input.startswith("FINDBACK:PICKUP:"):
        parts = raw_input.split(":")
        if len(parts) == 4:
            try:
                claim_hint_id = uuid.UUID(parts[2])
            except ValueError:
                claim_hint_id = None
            token_candidate = parts[3]

    digest = hash_token(token_candidate)
    ht = db.scalar(
        select(HandoverToken).where(
            (HandoverToken.token_digest == digest) | (HandoverToken.short_code_digest == digest)
        )
    )

    now = datetime.now(timezone.utc)
    if not ht:
        if claim_hint_id:
            hint_ht = db.scalar(select(HandoverToken).where(HandoverToken.claim_id == claim_hint_id))
            if hint_ht:
                hint_ht.failed_attempts += 1
                if hint_ht.failed_attempts >= hint_ht.max_attempts:
                    hint_ht.invalidated_at = now
                _append_handover_event(
                    db,
                    handover_token_id=hint_ht.id,
                    claim_id=hint_ht.claim_id,
                    found_report_id=hint_ht.found_report_id,
                    custodian_user_id=user.id,
                    event_type="verification_failed_invalid_token",
                    success=False,
                    reason="Presented token did not match stored digest.",
                )
                db.commit()
        raise HTTPException(status_code=400, detail="Invalid pickup code or token.")

    found = db.get(FoundReport, ht.found_report_id)
    claim = db.get(OwnershipClaim, ht.claim_id)
    if not found or not claim:
        raise HTTPException(status_code=404, detail="Associated claim or item not found.")
    ensure_campus_access(db, user, found.campus_id, request)

    if ht.used_at is not None or claim.status == "handed_over" or found.custody_status == "returned":
        _append_handover_event(
            db,
            handover_token_id=ht.id,
            claim_id=claim.id,
            found_report_id=found.id,
            custodian_user_id=user.id,
            event_type="token_reuse_rejected",
            success=False,
            reason="Rejected attempt to reuse an already-redeemed handover token.",
        )
        db.commit()
        raise HTTPException(status_code=409, detail="Handover token has already been used and cannot be reused.")

    if ht.invalidated_at is not None or ht.failed_attempts >= ht.max_attempts:
        _append_handover_event(
            db,
            handover_token_id=ht.id,
            claim_id=claim.id,
            found_report_id=found.id,
            custodian_user_id=user.id,
            event_type="token_invalidated_rejected",
            success=False,
            reason="Token invalidated due to excessive verification attempts.",
        )
        db.commit()
        raise HTTPException(status_code=410, detail="Handover token has been invalidated.")

    if _ensure_utc(ht.expires_at) <= now:
        _append_handover_event(
            db,
            handover_token_id=ht.id,
            claim_id=claim.id,
            found_report_id=found.id,
            custodian_user_id=user.id,
            event_type="token_expired_rejected",
            success=False,
            reason="Rejected expired handover token.",
        )
        db.commit()
        raise HTTPException(status_code=410, detail="Handover token has expired.")

    # Single atomic transaction: invalidate token, mark claim handed_over, found item returned, lost item recovered
    ht.used_at = now
    claim.status = "handed_over"
    found.custody_status = "returned"
    if claim.lost_report_id:
        lost = db.get(LostReport, claim.lost_report_id)
        if lost:
            lost.status = "recovered"

    db.add(
        CustodyRecord(
            found_report_id=found.id,
            custodian_user_id=user.id,
            campus_id=found.campus_id,
            action="item_handed_over",
            notes=payload.notes or "Verified single-use handover token and released item.",
        )
    )
    ev = _append_handover_event(
        db,
        handover_token_id=ht.id,
        claim_id=claim.id,
        found_report_id=found.id,
        custodian_user_id=user.id,
        event_type="handover_completed",
        success=True,
        reason="Single-use token verified; item released to rightful owner.",
    )
    create_notification(
        db,
        user_id=claim.claimant_user_id,
        event_type="handover_completed",
        title="Item Returned — Handover Complete",
        message=f"Your item '{found.item_name}' has been securely handed over and marked returned.",
        link_url="/recovery-history",
    )
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="handover_completed",
        resource_type="handover_token",
        resource_id=str(ht.id),
        campus_id=found.campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={"event_hash": ev.event_hash},
    )
    db.commit()

    return {
        "message": "Handover verified and completed successfully.",
        "claim_id": str(claim.id),
        "found_report_id": str(found.id),
        "item_name": found.item_name,
        "handed_over_at": now.isoformat(),
        "audit_event_hash": ev.event_hash,
    }


@router.get("/custodian/history")
def get_custodian_handover_history(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    if not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Custodian or administrator role required.")

    stmt = select(HandoverEvent).join(FoundReport, HandoverEvent.found_report_id == FoundReport.id)
    if "admin" not in roles:
        campuses = get_custodian_campus_ids(db, user.id)
        stmt = stmt.where(FoundReport.campus_id.in_(campuses))

    events = db.scalars(stmt.order_by(HandoverEvent.created_at.desc()).limit(100)).all()
    return [
        {
            "id": str(e.id),
            "claim_id": str(e.claim_id),
            "found_report_id": str(e.found_report_id),
            "event_type": e.event_type,
            "success": e.success,
            "reason": e.reason,
            "prev_event_hash": e.prev_event_hash,
            "event_hash": e.event_hash,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]
