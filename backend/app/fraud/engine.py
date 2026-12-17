from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.audit_models import HandoverEvent, SecurityEvent
from app.models.domain_models import ClaimEvidence, FoundReport, FraudAssessment, LostReport, OwnershipClaim


# Deterministic, documented weighted fraud rules (zero demographic attributes)
FRAUD_RULES = {
    "EXCESSIVE_CLAIM_ATTEMPTS": {
        "weight": 25,
        "description": "User submitted 3 or more claims within the last 24 hours.",
    },
    "REPEATED_REJECTED_CLAIMS": {
        "weight": 25,
        "description": "User has 2 or more previously rejected ownership claims.",
    },
    "COMPETING_CLAIMS_ON_ITEM": {
        "weight": 15,
        "description": "Multiple active claims are competing for the same found item.",
    },
    "DUPLICATE_EVIDENCE_UPLOAD": {
        "weight": 30,
        "description": "Uploaded evidence hash matches evidence previously submitted on a different claim.",
    },
    "RAPID_SUBMISSION_BURST": {
        "weight": 20,
        "description": "Multiple claims or reports submitted within a 3-minute burst window.",
    },
    "CONTRADICTORY_TIMELINE_OR_CAMPUS": {
        "weight": 15,
        "description": "Claimed lost report campus differs from found item campus or timeline is contradictory (>48h after found).",
    },
    "UNAUTHORIZED_ACCESS_HISTORY": {
        "weight": 25,
        "description": "Recent unauthorized resource access or CSRF/rate-limit security events recorded.",
    },
    "HANDOVER_TOKEN_ABUSE": {
        "weight": 30,
        "description": "History of failed, expired, or replayed handover token attempts.",
    },
}


def classify_risk_level(score: int) -> str:
    if score >= 75:
        return "manual_review_required"
    if score >= 50:
        return "high"
    if score >= 25:
        return "medium"
    return "low"


def evaluate_claim_fraud_risk(
    db: Session,
    claim: OwnershipClaim,
    evidence_hashes: list[str] | None = None,
) -> FraudAssessment:
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)
    three_min_ago = now - timedelta(minutes=3)

    triggered: list[dict] = []

    def add_rule(code: str, detail: str) -> None:
        rule = FRAUD_RULES[code]
        triggered.append(
            {
                "rule_code": code,
                "weight": rule["weight"],
                "description": rule["description"],
                "detail": detail,
            }
        )

    # 1. Excessive claim attempts in 24h
    recent_claims_count = db.scalar(
        select(func.count(OwnershipClaim.id)).where(
            OwnershipClaim.claimant_user_id == claim.claimant_user_id,
            OwnershipClaim.created_at >= day_ago,
        )
    ) or 0
    if recent_claims_count >= 3:
        add_rule("EXCESSIVE_CLAIM_ATTEMPTS", f"{recent_claims_count} claims submitted in 24h.")

    # 2. Repeated rejected claims
    rejected_count = db.scalar(
        select(func.count(OwnershipClaim.id)).where(
            OwnershipClaim.claimant_user_id == claim.claimant_user_id,
            OwnershipClaim.status == "rejected",
        )
    ) or 0
    if rejected_count >= 2:
        add_rule("REPEATED_REJECTED_CLAIMS", f"{rejected_count} prior rejected claims on record.")

    # 3. Multiple competing claims for the same item
    competing_count = db.scalar(
        select(func.count(OwnershipClaim.id)).where(
            OwnershipClaim.found_report_id == claim.found_report_id,
            OwnershipClaim.status.in_(["pending_review", "additional_evidence_requested"]),
        )
    ) or 0
    if competing_count >= 2:
        add_rule("COMPETING_CLAIMS_ON_ITEM", f"{competing_count} active competing claims on this found item.")

    # 4. Duplicate evidence uploads across distinct claims
    hashes_to_check = evidence_hashes or []
    if hashes_to_check:
        dup = db.scalar(
            select(ClaimEvidence).where(
                ClaimEvidence.sha256_digest.in_(hashes_to_check),
                ClaimEvidence.claim_id != claim.id,
            )
        )
        if dup:
            add_rule("DUPLICATE_EVIDENCE_UPLOAD", "Evidence payload/image digest matches an earlier claim.")

    # 5. Rapid submission burst
    burst_count = db.scalar(
        select(func.count(OwnershipClaim.id)).where(
            OwnershipClaim.claimant_user_id == claim.claimant_user_id,
            OwnershipClaim.created_at >= three_min_ago,
        )
    ) or 0
    if burst_count >= 2:
        add_rule("RAPID_SUBMISSION_BURST", f"{burst_count} claims submitted within 3 minutes.")

    # 6. Contradictory timeline or campus
    found = db.get(FoundReport, claim.found_report_id)
    lost = db.get(LostReport, claim.lost_report_id) if claim.lost_report_id else None
    if found and lost:
        if found.campus_id != lost.campus_id:
            add_rule("CONTRADICTORY_TIMELINE_OR_CAMPUS", "Lost report campus differs from found item campus.")
        else:
            f_dt = found.approx_found_at.replace(tzinfo=timezone.utc) if found.approx_found_at.tzinfo is None else found.approx_found_at
            l_dt = lost.approx_lost_at.replace(tzinfo=timezone.utc) if lost.approx_lost_at.tzinfo is None else lost.approx_lost_at
            if (f_dt - l_dt).total_seconds() < -48 * 3600:
                add_rule("CONTRADICTORY_TIMELINE_OR_CAMPUS", "Item was found more than 48 hours before reported loss time.")

    # 7. Suspicious security events
    sec_count = db.scalar(
        select(func.count(SecurityEvent.id)).where(
            SecurityEvent.user_id == claim.claimant_user_id,
            SecurityEvent.severity.in_(["warning", "high"]),
            SecurityEvent.created_at >= day_ago,
        )
    ) or 0
    if sec_count >= 2:
        add_rule("UNAUTHORIZED_ACCESS_HISTORY", f"{sec_count} security warning/high events in last 24h.")

    # 8. Handover token abuse
    failed_handovers = db.scalar(
        select(func.count(HandoverEvent.id))
        .join(OwnershipClaim, HandoverEvent.claim_id == OwnershipClaim.id)
        .where(
            OwnershipClaim.claimant_user_id == claim.claimant_user_id,
            HandoverEvent.success.is_(False),
        )
    ) or 0
    if failed_handovers >= 2:
        add_rule("HANDOVER_TOKEN_ABUSE", f"{failed_handovers} failed handover verification attempts linked to account.")

    risk_score = min(100, sum(item["weight"] for item in triggered))
    risk_level = classify_risk_level(risk_score)
    if not triggered:
        explanation = "No automated fraud-risk heuristics triggered. Risk score 0 (low). Standard custodian review applies."
    else:
        codes = ", ".join(r["rule_code"] for r in triggered)
        explanation = (
            f"Risk score {risk_score}/100 ({risk_level}). Triggered rules: {codes}. "
            "Risk flags are decision-support signals for custodian review, never automatic proof of fraud."
        )

    existing = db.scalar(select(FraudAssessment).where(FraudAssessment.claim_id == claim.id))
    if existing:
        existing.risk_score = risk_score
        existing.risk_level = risk_level
        existing.triggered_rules_json = triggered
        existing.explanation = explanation
        existing.assessed_at = now
        return existing

    assessment = FraudAssessment(
        claim_id=claim.id,
        user_id=claim.claimant_user_id,
        risk_score=risk_score,
        risk_level=risk_level,
        triggered_rules_json=triggered,
        explanation=explanation,
        assessed_at=now,
    )
    db.add(assessment)
    return assessment
