from datetime import datetime, timezone
import statistics
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.models.audit_models import ApplicationSetting, AuditLog, Notification, SecurityEvent
from app.models.auth_models import Campus, CustodianAssignment, Role, User, UserRole
from app.models.domain_models import FoundReport, FraudAssessment, LostReport, Match, OwnershipClaim
from app.schemas.schemas import AssignCustodianRequest, NotificationResponse, RoleAssignRequest, UserPublic
from app.security.auth import (
    get_current_user,
    get_custodian_campus_ids,
    get_user_role_names,
    record_audit_log,
    require_roles,
)


router = APIRouter(tags=["notifications", "analytics", "admin", "health"])


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


# --- Health ---
@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {
        "status": "healthy",
        "service": "findback-ai-backend",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# --- Notifications ---
@router.get("/notifications", response_model=list[NotificationResponse])
def list_notifications(
    unread_only: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return db.scalars(stmt.order_by(Notification.created_at.desc()).limit(50)).all()


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notification_id)
    if not notif or notif.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"id": str(notif.id), "is_read": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False))).all()
    for n in rows:
        n.is_read = True
    db.commit()
    return {"updated": len(rows)}


# --- Real Database Analytics ---
@router.get("/analytics/overview")
def get_analytics_overview(
    include_demo: bool = Query(default=True),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    is_privileged = bool(roles.intersection({"custodian", "admin"}))

    lost_q = select(LostReport)
    found_q = select(FoundReport)
    claim_q = select(OwnershipClaim).join(FoundReport, OwnershipClaim.found_report_id == FoundReport.id)
    match_q = select(Match)

    if not include_demo:
        lost_q = lost_q.where(LostReport.is_demo.is_(False))
        found_q = found_q.where(FoundReport.is_demo.is_(False))
        claim_q = claim_q.where(OwnershipClaim.is_demo.is_(False))
        match_q = match_q.where(Match.is_demo.is_(False))

    if not is_privileged:
        lost_q = lost_q.where(LostReport.user_id == user.id)
        claim_q = claim_q.where(OwnershipClaim.claimant_user_id == user.id)
    elif "custodian" in roles and "admin" not in roles:
        campuses = get_custodian_campus_ids(db, user.id)
        lost_q = lost_q.where(LostReport.campus_id.in_(campuses))
        found_q = found_q.where(FoundReport.campus_id.in_(campuses))
        claim_q = claim_q.where(FoundReport.campus_id.in_(campuses))

    lost_rows = db.scalars(lost_q).all()
    found_rows = db.scalars(found_q).all()
    claim_rows = db.scalars(claim_q).all()
    match_rows = db.scalars(match_q).all()

    active_lost = sum(1 for r in lost_rows if r.status in ("active", "matched"))
    total_found = len(found_rows)
    returned_items = sum(1 for r in found_rows if r.custody_status == "returned")
    pending_claims = sum(1 for c in claim_rows if c.status in ("pending_review", "additional_evidence_requested"))
    approved_claims = sum(1 for c in claim_rows if c.status in ("approved", "handed_over"))

    # Defined denominator: recovered items / total found items (excluding withdrawn)
    eligible_found_denom = sum(1 for r in found_rows if r.custody_status != "withdrawn")
    recovery_rate_pct = round((returned_items / eligible_found_denom) * 100.0, 2) if eligible_found_denom > 0 else 0.0

    # Recovery times (hours from found report creation to claim review/handover)
    recovery_hours: list[float] = []
    review_hours: list[float] = []
    found_map = {f.id: f for f in found_rows}
    for c in claim_rows:
        if c.reviewed_at:
            diff_rev = (_ensure_utc(c.reviewed_at) - _ensure_utc(c.created_at)).total_seconds() / 3600.0
            if diff_rev >= 0:
                review_hours.append(diff_rev)
        if c.status == "handed_over" and c.found_report_id in found_map:
            f = found_map[c.found_report_id]
            diff_rec = (_ensure_utc(c.updated_at) - _ensure_utc(f.created_at)).total_seconds() / 3600.0
            if diff_rec >= 0:
                recovery_hours.append(diff_rec)

    avg_recovery_h = round(sum(recovery_hours) / len(recovery_hours), 2) if recovery_hours else None
    med_recovery_h = round(statistics.median(recovery_hours), 2) if recovery_hours else None
    med_review_h = round(statistics.median(review_hours), 2) if review_hours else None

    # Category breakdown
    cat_counts: dict[str, dict[str, int]] = {}
    for r in lost_rows:
        cat_counts.setdefault(r.category, {"lost": 0, "found": 0})["lost"] += 1
    for r in found_rows:
        cat_counts.setdefault(r.category, {"lost": 0, "found": 0})["found"] += 1
    category_breakdown = [{"category": k, "lost": v["lost"], "found": v["found"]} for k, v in sorted(cat_counts.items())]

    # Match score distribution
    score_bands = [
        {"band": "85-100 (Strong)", "count": sum(1 for m in match_rows if m.overall_score >= 85)},
        {"band": "65-84 (Potential)", "count": sum(1 for m in match_rows if 65 <= m.overall_score < 85)},
        {"band": "0-64 (Low)", "count": sum(1 for m in match_rows if m.overall_score < 65)},
    ]

    # Date-wise trends
    date_buckets: dict[str, dict[str, int]] = {}
    for r in found_rows:
        d = _ensure_utc(r.created_at).strftime("%Y-%m-%d")
        date_buckets.setdefault(d, {"found": 0, "returned": 0})["found"] += 1
        if r.custody_status == "returned":
            date_buckets[d]["returned"] += 1
    date_trends = [{"date": k, "found": v["found"], "returned": v["returned"]} for k, v in sorted(date_buckets.items())]

    # Flagged claims count (medium / high / manual_review_required)
    claim_ids = [c.id for c in claim_rows]
    flagged_claims = 0
    if claim_ids:
        flagged_claims = db.scalar(
            select(func.count(FraudAssessment.id)).where(
                FraudAssessment.claim_id.in_(claim_ids),
                FraudAssessment.risk_level != "low",
            )
        ) or 0

    return {
        "scope": "campus_or_global" if is_privileged else "personal",
        "includes_demo_records": include_demo,
        "summary": {
            "active_lost_reports": active_lost,
            "total_lost_reports": len(lost_rows),
            "total_found_reports": total_found,
            "pending_claims": pending_claims,
            "approved_claims": approved_claims,
            "recovered_items": returned_items,
            "recovery_rate_percent": recovery_rate_pct,
            "recovery_rate_denominator": eligible_found_denom,
            "avg_recovery_hours": avg_recovery_h,
            "median_recovery_hours": med_recovery_h,
            "median_custodian_review_hours": med_review_h,
            "flagged_claims": flagged_claims,
            "demo_lost_count": sum(1 for r in lost_rows if r.is_demo),
            "production_lost_count": sum(1 for r in lost_rows if not r.is_demo),
        },
        "category_breakdown": category_breakdown,
        "match_score_distribution": score_bands,
        "date_trends": date_trends,
    }


# --- Recovery History for Users ---
@router.get("/recovery-history")
def get_recovery_history(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claims = db.scalars(
        select(OwnershipClaim)
        .where(OwnershipClaim.claimant_user_id == user.id, OwnershipClaim.status == "handed_over")
        .order_by(OwnershipClaim.updated_at.desc())
    ).all()
    items = []
    for c in claims:
        found = db.get(FoundReport, c.found_report_id)
        if found:
            items.append(
                {
                    "claim_id": str(c.id),
                    "found_report_id": str(found.id),
                    "item_name": found.item_name,
                    "category": found.category,
                    "desk_location": found.desk_location,
                    "recovered_at": c.updated_at.isoformat(),
                }
            )
    return items


# --- Admin Endpoints ---
@router.get("/admin/users", response_model=list[UserPublic])
def admin_list_users(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    users = db.scalars(
        select(User).options(joinedload(User.roles).joinedload(UserRole.role)).order_by(User.created_at.desc())
    ).unique().all()
    result = []
    for u in users:
        roles = sorted({ur.role.name for ur in u.roles if ur.role})
        campus_ids = get_custodian_campus_ids(db, u.id) if "custodian" in roles else []
        result.append(
            UserPublic(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                contact_preference=u.contact_preference,
                phone_hint=u.phone_hint,
                is_active=u.is_active,
                is_demo=u.is_demo,
                roles=roles,
                custodian_campus_ids=campus_ids,
                created_at=u.created_at,
            )
        )
    return result


@router.post("/admin/users/{user_id}/roles")
def admin_assign_role(
    user_id: uuid.UUID,
    payload: RoleAssignRequest,
    request: Request,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    role = db.scalar(select(Role).where(Role.name == payload.role_name))
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")
    existing = db.scalar(select(UserRole).where(UserRole.user_id == target.id, UserRole.role_id == role.id))
    if not existing:
        db.add(UserRole(user_id=target.id, role_id=role.id, assigned_by=admin_user.id))
        record_audit_log(
            db,
            actor_user_id=admin_user.id,
            action="role_assigned",
            resource_type="user",
            resource_id=str(target.id),
            correlation_id=getattr(request.state, "correlation_id", None),
            metadata={"role": payload.role_name},
        )
        db.commit()
    return {"message": f"Role '{payload.role_name}' assigned to {target.email}."}


@router.post("/admin/custodians")
def admin_assign_custodian(
    payload: AssignCustodianRequest,
    request: Request,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    target = db.get(User, payload.user_id)
    campus = db.get(Campus, payload.campus_id)
    if not target or not campus:
        raise HTTPException(status_code=404, detail="User or campus not found.")

    custodian_role = db.scalar(select(Role).where(Role.name == "custodian"))
    if custodian_role:
        has_role = db.scalar(select(UserRole).where(UserRole.user_id == target.id, UserRole.role_id == custodian_role.id))
        if not has_role:
            db.add(UserRole(user_id=target.id, role_id=custodian_role.id, assigned_by=admin_user.id))

    existing_assign = db.scalar(
        select(CustodianAssignment).where(
            CustodianAssignment.user_id == target.id, CustodianAssignment.campus_id == campus.id
        )
    )
    if existing_assign:
        existing_assign.badge_number = payload.badge_number.strip()
        existing_assign.desk_name = payload.desk_name.strip()
        existing_assign.is_active = True
    else:
        db.add(
            CustodianAssignment(
                user_id=target.id,
                campus_id=campus.id,
                badge_number=payload.badge_number.strip(),
                desk_name=payload.desk_name.strip(),
            )
        )

    record_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="custodian_assigned",
        resource_type="custodian_assignment",
        resource_id=str(target.id),
        campus_id=campus.id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    return {"message": f"Custodian assignment saved for {target.email} at {campus.name}."}


@router.get("/admin/audit-logs")
def admin_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    events = db.scalars(select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(limit)).all()
    return {
        "audit_logs": [
            {
                "id": str(log_row.id),
                "actor_user_id": str(log_row.actor_user_id) if log_row.actor_user_id else None,
                "action": log_row.action,
                "resource_type": log_row.resource_type,
                "resource_id": log_row.resource_id,
                "correlation_id": log_row.correlation_id,
                "created_at": log_row.created_at.isoformat(),
            }
            for log_row in logs
        ],
        "security_events": [
            {
                "id": str(e.id),
                "user_id": str(e.user_id) if e.user_id else None,
                "event_type": e.event_type,
                "severity": e.severity,
                "ip_address": e.ip_address,
                "details": e.details_json,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
    }


@router.get("/admin/settings")
def get_application_settings(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(ApplicationSetting)).all()
    return [{"key": r.key, "value": r.value_json, "description": r.description} for r in rows]


@router.patch("/admin/settings/{key}")
def update_application_setting(
    key: str,
    value: dict,
    request: Request,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    row = db.get(ApplicationSetting, key)
    if not row:
        raise HTTPException(status_code=404, detail="Setting not found.")
    row.value_json = value
    row.updated_by = admin_user.id
    record_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="application_setting_updated",
        resource_type="application_setting",
        resource_id=key,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    return {"key": row.key, "value": row.value_json}
