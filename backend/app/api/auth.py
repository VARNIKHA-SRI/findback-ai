from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth_models import PasswordResetToken, Role, User, UserRole, UserSession
from app.schemas.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserPublic,
)
from app.security.auth import (
    clear_auth_cookies,
    get_current_session_and_user,
    get_custodian_campus_ids,
    get_user_role_names,
    record_audit_log,
    record_security_event,
    set_auth_cookies,
)
from app.security.crypto import (
    generate_secure_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_password,
)
from app.security.rate_limit import get_client_ip, rate_limiter
from app.services.email_service import send_password_reset_email


router = APIRouter(tags=["auth", "users"])


def _build_user_public(db: Session, user: User, csrf_token: str | None = None) -> UserPublic:
    roles = get_user_role_names(user)
    campus_ids = get_custodian_campus_ids(db, user.id) if "custodian" in roles else []
    return UserPublic(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        contact_preference=user.contact_preference,
        phone_hint=user.phone_hint,
        is_active=user.is_active,
        is_demo=user.is_demo,
        roles=roles,
        custodian_campus_ids=campus_ids,
        csrf_token=csrf_token,
        created_at=user.created_at,
    )


@router.post("/auth/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    rate_limiter.check(f"register:{ip}", limit=10, window_seconds=300)

    email_norm = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email_norm))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user_role = db.scalar(select(Role).where(Role.name == "user"))
    if not user_role:
        raise HTTPException(status_code=500, detail="System roles not initialized.")

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        contact_preference=payload.contact_preference,
        is_active=True,
        is_verified=True,
        is_demo=False,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=user_role.id))

    settings = get_settings()
    raw_token = generate_secure_token(32)
    csrf_token = generate_secure_token(24)
    session_obj = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        csrf_token=csrf_token,
        ip_address=ip,
        user_agent=request.headers.get("user-agent", "")[:500],
        expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.SESSION_TTL_HOURS),
    )
    db.add(session_obj)
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="user_registered",
        resource_type="user",
        resource_id=str(user.id),
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()

    loaded_user = db.scalar(
        select(User).options(joinedload(User.roles).joinedload(UserRole.role)).where(User.id == user.id)
    )
    set_auth_cookies(response, raw_token, csrf_token)
    return _build_user_public(db, loaded_user, csrf_token=csrf_token)  # type: ignore[arg-type]


@router.post("/auth/login", response_model=UserPublic)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    rate_limiter.check(f"login:{ip}", limit=20, window_seconds=300)

    email_norm = payload.email.strip().lower()
    user = db.scalar(
        select(User).options(joinedload(User.roles).joinedload(UserRole.role)).where(User.email == email_norm)
    )
    if not user or not verify_password(payload.password, user.password_hash):
        record_security_event(
            db,
            event_type="failed_login_attempt",
            severity="warning",
            user_id=user.id if user else None,
            ip_address=ip,
            correlation_id=getattr(request.state, "correlation_id", None),
            details={"email": email_norm},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    settings = get_settings()
    raw_token = generate_secure_token(32)
    csrf_token = generate_secure_token(24)
    session_obj = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        csrf_token=csrf_token,
        ip_address=ip,
        user_agent=request.headers.get("user-agent", "")[:500],
        expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.SESSION_TTL_HOURS),
    )
    db.add(session_obj)
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="user_logged_in",
        resource_type="session",
        resource_id=str(session_obj.id),
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()

    set_auth_cookies(response, raw_token, csrf_token)
    return _build_user_public(db, user, csrf_token=csrf_token)


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
):
    session_obj, user = session_and_user
    session_obj.revoked_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="user_logged_out",
        resource_type="session",
        resource_id=str(session_obj.id),
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.get("/auth/me", response_model=UserPublic)
def get_me(
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
):
    session_obj, user = session_and_user
    return _build_user_public(db, user, csrf_token=session_obj.csrf_token)


@router.post("/auth/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    rate_limiter.check(f"forgot_pw:{ip}", limit=6, window_seconds=300)

    email_norm = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm, User.is_active.is_(True)))
    delivery_info = {"email_sent": False, "delivery": "none"}
    if user:
        raw_reset = generate_secure_token(32)
        prt = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_reset),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        db.add(prt)
        record_audit_log(
            db,
            actor_user_id=user.id,
            action="password_reset_requested",
            resource_type="user",
            resource_id=str(user.id),
            correlation_id=getattr(request.state, "correlation_id", None),
        )
        db.commit()
        delivery_info = send_password_reset_email(user.email, raw_reset)

    return {
        "message": "If an active account exists for that email, a password reset instruction has been processed.",
        "email_sent": delivery_info.get("email_sent", False),
        "delivery_mode": delivery_info.get("delivery", "none"),
    }


@router.post("/auth/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    rate_limiter.check(f"reset_pw:{ip}", limit=10, window_seconds=300)

    digest = hash_token(payload.token.strip())
    prt = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == digest))
    now = datetime.now(timezone.utc)
    if not prt or prt.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or used reset token.")
    exp = prt.expires_at.replace(tzinfo=timezone.utc) if prt.expires_at.tzinfo is None else prt.expires_at
    if exp <= now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password reset token has expired.")

    user = db.get(User, prt.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account unavailable.")

    user.password_hash = hash_password(payload.new_password)
    prt.used_at = now
    # Revoke all existing sessions on password reset
    active_sessions = db.scalars(
        select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
    ).all()
    for s in active_sessions:
        s.revoked_at = now

    record_audit_log(
        db,
        actor_user_id=user.id,
        action="password_reset_completed",
        resource_type="user",
        resource_id=str(user.id),
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    return {"message": "Password reset successful. Please sign in with your new password."}


@router.get("/users/me", response_model=UserPublic)
def get_profile(
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
):
    session_obj, user = session_and_user
    return _build_user_public(db, user, csrf_token=session_obj.csrf_token)


@router.patch("/users/me", response_model=UserPublic)
def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
):
    session_obj, user = session_and_user
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.contact_preference is not None:
        user.contact_preference = payload.contact_preference
    if payload.phone_hint is not None:
        user.phone_hint = payload.phone_hint.strip() or None

    record_audit_log(
        db,
        actor_user_id=user.id,
        action="profile_updated",
        resource_type="user",
        resource_id=str(user.id),
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(user)
    return _build_user_public(db, user, csrf_token=session_obj.csrf_token)


@router.post("/users/me/request-deletion")
def request_account_deletion(
    request: Request,
    response: Response,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
):
    session_obj, user = session_and_user
    now = datetime.now(timezone.utc)
    user.deletion_requested_at = now
    user.is_active = False
    session_obj.revoked_at = now
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="account_deletion_requested",
        resource_type="user",
        resource_id=str(user.id),
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    clear_auth_cookies(response)
    return {
        "message": "Account deactivation and deletion request recorded. Active sessions have been terminated.",
        "deletion_requested_at": now.isoformat(),
    }
