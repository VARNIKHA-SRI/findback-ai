from datetime import datetime, timezone
import hmac
from typing import Iterable
import uuid
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth_models import CustodianAssignment, User, UserRole, UserSession
from app.models.audit_models import AuditLog, Notification, SecurityEvent
from app.security.crypto import hash_token


SESSION_COOKIE_NAME = "findback_session"
CSRF_COOKIE_NAME = "findback_csrf"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def record_security_event(
    db: Session,
    event_type: str,
    severity: str = "info",
    user_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    correlation_id: str | None = None,
    details: dict | None = None,
) -> None:
    evt = SecurityEvent(
        user_id=user_id,
        event_type=event_type,
        severity=severity,
        ip_address=ip_address,
        correlation_id=correlation_id,
        details_json=details or {},
    )
    db.add(evt)


def record_audit_log(
    db: Session,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str,
    campus_id: uuid.UUID | None = None,
    correlation_id: str | None = None,
    metadata: dict | None = None,
) -> None:
    log = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        campus_id=campus_id,
        correlation_id=correlation_id,
        metadata_json=metadata or {},
    )
    db.add(log)


def create_notification(
    db: Session,
    user_id: uuid.UUID,
    event_type: str,
    title: str,
    message: str,
    link_url: str | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title,
        message=message,
        link_url=link_url,
    )
    db.add(notif)
    return notif


def set_auth_cookies(response: Response, raw_session_token: str, csrf_token: str) -> None:
    settings = get_settings()
    max_age = settings.SESSION_TTL_HOURS * 3600
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_session_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")


def get_user_role_names(user: User) -> list[str]:
    return sorted({ur.role.name for ur in user.roles if ur.role})


def get_custodian_campus_ids(db: Session, user_id: uuid.UUID) -> list[uuid.UUID]:
    rows = db.scalars(
        select(CustodianAssignment.campus_id).where(
            CustodianAssignment.user_id == user_id,
            CustodianAssignment.is_active.is_(True),
        )
    ).all()
    return list(rows)


def _extract_session_from_request(request: Request, db: Session) -> tuple[UserSession, User]:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_digest = hash_token(raw_token)
    session_obj = db.scalar(
        select(UserSession).where(UserSession.token_hash == token_digest)
    )
    now = datetime.now(timezone.utc)
    if not session_obj or session_obj.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or has been logged out.",
        )
    if _ensure_utc(session_obj.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired. Please sign in again.",
        )

    # Enforce CSRF token on cookie-authenticated state-changing requests
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        header_csrf = request.headers.get("X-CSRF-Token")
        if not header_csrf or not hmac.compare_digest(header_csrf, session_obj.csrf_token):
            record_security_event(
                db,
                event_type="csrf_validation_failed",
                severity="warning",
                user_id=session_obj.user_id,
                ip_address=request.client.host if request.client else None,
                correlation_id=getattr(request.state, "correlation_id", None),
                details={"path": str(request.url.path), "method": request.method},
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF token missing or invalid.",
            )

    user = db.scalar(
        select(User)
        .options(joinedload(User.roles).joinedload(UserRole.role))
        .where(User.id == session_obj.user_id)
    )
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or unavailable.",
        )
    return session_obj, user


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    _, user = _extract_session_from_request(request, db)
    return user


def get_current_session_and_user(
    request: Request, db: Session = Depends(get_db)
) -> tuple[UserSession, User]:
    return _extract_session_from_request(request, db)


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    if not request.cookies.get(SESSION_COOKIE_NAME):
        return None
    try:
        _, user = _extract_session_from_request(request, db)
        return user
    except HTTPException:
        return None


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _checker(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        user_roles = set(get_user_role_names(user))
        if not user_roles.intersection(allowed):
            record_security_event(
                db,
                event_type="unauthorized_role_access",
                severity="warning",
                user_id=user.id,
                ip_address=request.client.host if request.client else None,
                correlation_id=getattr(request.state, "correlation_id", None),
                details={"path": str(request.url.path), "required_roles": sorted(allowed)},
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return _checker


def ensure_campus_access(db: Session, user: User, campus_id: uuid.UUID, request: Request | None = None) -> None:
    roles = set(get_user_role_names(user))
    if "admin" in roles:
        return
    if "custodian" in roles:
        assigned = get_custodian_campus_ids(db, user.id)
        if campus_id in assigned:
            return
    record_security_event(
        db,
        event_type="cross_campus_unauthorized_access",
        severity="high",
        user_id=user.id,
        ip_address=request.client.host if request and request.client else None,
        correlation_id=getattr(request.state, "correlation_id", None) if request else None,
        details={"campus_id": str(campus_id)},
    )
    db.commit()
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: record belongs to a campus outside your authorized scope.",
    )
