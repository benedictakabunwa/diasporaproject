"""Authentication, Registration, MFA, Session Rotation, OTP Verification, and Lockout API."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, get_current_principal
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.core.security import (
    build_totp_provisioning_uri,
    create_signed_jwt,
    decode_signed_jwt,
    decrypt_mfa_secret,
    encrypt_mfa_secret,
    generate_numeric_otp,
    generate_opaque_refresh_token,
    generate_totp_secret,
    hash_opaque_token,
    hash_password,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)
from app.integrations.kyc_and_notifications import notification_outbox
from app.models.foundation import Role
from app.models.identity import (
    AccountStatus,
    OneTimeTokenPurpose,
    OneTimeVerificationToken,
    RefreshTokenSession,
    User,
    UserProfile,
    UserRole,
    VerificationStatus,
)
from app.modules.auth.schemas import (
    SELF_REGISTRABLE_PROFESSIONAL_ROLES,
    LoginRequest,
    MfaActivateRequest,
    MfaSetupResponse,
    MfaVerifyChallengeRequest,
    OtpConfirmRequest,
    PasswordChangeRequest,
    PasswordResetConfirmPayload,
    PasswordResetRequestPayload,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse,
    SandboxOtpPreview,
    StepUpConfirmRequest,
    StepUpTokenResponse,
    TokenBundleResponse,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication & Security"])

MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15
OTP_EXPIRY_MINUTES = 15


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _normalize_phone(phone: str | None) -> str | None:
    if phone is None:
        return None
    cleaned = "".join(ch for ch in phone.strip() if ch.isdigit() or ch == "+")
    return cleaned or None


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


async def _issue_otp(
    session: AsyncSession, *, user_id: uuid.UUID, purpose: OneTimeTokenPurpose
) -> str:
    raw_code = generate_numeric_otp(6)
    session.add(
        OneTimeVerificationToken(
            user_id=user_id,
            purpose=purpose.value,
            code_hash=hash_opaque_token(raw_code),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRY_MINUTES),
        )
    )
    return raw_code


async def _consume_otp(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    purpose: OneTimeTokenPurpose,
    raw_code: str,
) -> None:
    now = datetime.now(timezone.utc)
    code_hash = hash_opaque_token(raw_code.strip())
    token_row = await session.scalar(
        select(OneTimeVerificationToken)
        .where(
            OneTimeVerificationToken.user_id == user_id,
            OneTimeVerificationToken.purpose == purpose.value,
            OneTimeVerificationToken.code_hash == code_hash,
            OneTimeVerificationToken.consumed_at.is_(None),
        )
        .order_by(OneTimeVerificationToken.created_at.desc())
    )
    if token_row is None or _as_utc(token_row.expires_at) < now:
        raise DPHAppException(
            code="INVALID_OR_EXPIRED_VERIFICATION_CODE",
            message="The verification code is invalid or has expired.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    token_row.consumed_at = now


async def _load_user_global_roles(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    slugs = (
        await session.scalars(
            select(Role.slug)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id, UserRole.scope_project_id.is_(None))
        )
    ).all()
    return sorted(set(slugs))


async def _mint_session_tokens(
    session: AsyncSession,
    *,
    user: User,
    request: Request,
    family_id: uuid.UUID | None = None,
) -> TokenBundleResponse:
    settings = get_settings()
    roles = await _load_user_global_roles(session, user.id)
    access_token = create_signed_jwt(
        subject_user_id=user.id,
        roles=roles,
        token_type="access",
        expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )
    raw_refresh = generate_opaque_refresh_token()
    session.add(
        RefreshTokenSession(
            user_id=user.id,
            token_hash=hash_opaque_token(raw_refresh),
            family_id=family_id or uuid.uuid4(),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent", "")[:255] or None,
        )
    )
    return TokenBundleResponse(
        mfa_required=False,
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        roles=roles,
    )


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register an Investor or Professional account",
)
async def register_account(
    payload: RegisterRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> RegisterResponse:
    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise DPHAppException(
            code="WEAK_PASSWORD",
            message=str(exc),
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    normalized_email = _normalize_email(payload.email)
    normalized_phone = _normalize_phone(payload.phone_number)

    if await session.scalar(select(User.id).where(User.email == normalized_email)):
        raise DPHAppException(
            code="EMAIL_ALREADY_REGISTERED",
            message="An account with this email address already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    if normalized_phone and await session.scalar(
        select(User.id).where(User.phone_number == normalized_phone)
    ):
        raise DPHAppException(
            code="PHONE_ALREADY_REGISTERED",
            message="An account with this phone number already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    if payload.account_type == "investor":
        requested_role_slugs = [SystemRole.INVESTOR.value]
    else:
        disallowed = set(payload.professional_capabilities) - SELF_REGISTRABLE_PROFESSIONAL_ROLES
        if disallowed:
            raise DPHAppException(
                code="FORBIDDEN_ROLE_SELECTION",
                message="Selected capabilities include restricted administrative or non-professional roles.",
                status_code=status.HTTP_403_FORBIDDEN,
                details={"disallowed_roles": sorted(disallowed)},
            )
        requested_role_slugs = sorted(
            {SystemRole.PROFESSIONAL.value, *payload.professional_capabilities}
        )

    role_rows = (
        await session.scalars(select(Role).where(Role.slug.in_(requested_role_slugs)))
    ).all()
    if len(role_rows) != len(requested_role_slugs):
        raise DPHAppException(
            code="ROLES_NOT_SEEDED",
            message="System roles are not yet initialized in the database.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    user = User(
        email=normalized_email,
        phone_number=normalized_phone,
        password_hash=hash_password(payload.password),
        is_email_verified=False,
        is_phone_verified=False,
        mfa_enabled=False,
        account_status=AccountStatus.ACTIVE.value,
        kyc_verification_status=VerificationStatus.UNSUBMITTED.value,
    )
    session.add(user)
    await session.flush()

    session.add(
        UserProfile(
            user_id=user.id,
            first_name=payload.first_name.strip(),
            last_name=payload.last_name.strip(),
            country_of_residence_iso=payload.country_of_residence_iso.upper(),
            nationality_iso=payload.nationality_iso.upper(),
        )
    )

    for role in role_rows:
        session.add(UserRole(user_id=user.id, role_id=role.id, scope_project_id=None))

    email_otp = await _issue_otp(
        session, user_id=user.id, purpose=OneTimeTokenPurpose.EMAIL_VERIFICATION
    )
    await notification_outbox.send_verification_message(
        channel="email",
        recipient=user.email,
        subject="Verify your Diaspora Project Hub email",
        template="email_verification_otp",
    )

    phone_otp: str | None = None
    if normalized_phone:
        phone_otp = await _issue_otp(
            session, user_id=user.id, purpose=OneTimeTokenPurpose.PHONE_VERIFICATION
        )
        await notification_outbox.send_verification_message(
            channel="sms",
            recipient=normalized_phone,
            subject="DPH Phone Verification",
            template="phone_verification_otp",
        )

    await record_audit_event(
        session,
        action="auth.register",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        new_values={"email": user.email, "roles": requested_role_slugs},
        request=request,
    )
    await session.commit()

    settings = get_settings()
    preview = (
        SandboxOtpPreview(email_otp=email_otp, phone_otp=phone_otp)
        if settings.ENVIRONMENT in {"development", "test"}
        else None
    )

    return RegisterResponse(
        user_id=str(user.id),
        email=user.email,
        assigned_roles=requested_role_slugs,
        is_email_verified=user.is_email_verified,
        is_phone_verified=user.is_phone_verified,
        kyc_verification_status=user.kyc_verification_status,
        sandbox_otp_preview=preview,
    )


@router.post("/login", response_model=TokenBundleResponse, summary="Authenticate with password")
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TokenBundleResponse:
    now = datetime.now(timezone.utc)
    normalized_email = _normalize_email(payload.email)
    user = await session.scalar(
        select(User).where(User.email == normalized_email, User.deleted_at.is_(None))
    )

    if user is None:
        raise DPHAppException(
            code="INVALID_CREDENTIALS",
            message="Invalid email address or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if user.locked_until and _as_utc(user.locked_until) > now:
        raise DPHAppException(
            code="ACCOUNT_TEMPORARILY_LOCKED",
            message="Account is temporarily locked due to repeated failed sign-in attempts.",
            status_code=status.HTTP_423_LOCKED,
            details={"locked_until": _as_utc(user.locked_until).isoformat()},
        )

    if user.account_status == AccountStatus.SUSPENDED.value:
        raise DPHAppException(
            code="ACCOUNT_SUSPENDED",
            message="Account has been suspended. Contact DPH Compliance or Customer Support.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
            await record_audit_event(
                session,
                action="auth.account_locked",
                resource_type="user",
                resource_id=str(user.id),
                actor_user_id=user.id,
                new_values={"failed_login_attempts": user.failed_login_attempts},
                request=request,
            )
        await session.commit()
        raise DPHAppException(
            code="INVALID_CREDENTIALS",
            message="Invalid email address or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    roles = await _load_user_global_roles(session, user.id)

    if user.mfa_enabled:
        challenge_token = create_signed_jwt(
            subject_user_id=user.id,
            roles=roles,
            token_type="mfa_challenge",
            expires_minutes=5,
        )
        await session.commit()
        return TokenBundleResponse(
            mfa_required=True,
            mfa_challenge_token=challenge_token,
            roles=roles,
        )

    user.last_login_at = now
    bundle = await _mint_session_tokens(session, user=user, request=request)
    await record_audit_event(
        session,
        action="auth.login_success",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        request=request,
    )
    await session.commit()
    return bundle


@router.post(
    "/mfa/setup",
    response_model=MfaSetupResponse,
    summary="Generate TOTP MFA secret and provisioning URI",
)
async def setup_mfa(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MfaSetupResponse:
    secret = generate_totp_secret()
    principal.user.mfa_secret_encrypted = encrypt_mfa_secret(secret)
    await session.commit()
    return MfaSetupResponse(
        provisioning_uri=build_totp_provisioning_uri(secret, principal.user.email),
        manual_entry_key=secret,
        mfa_enabled=principal.user.mfa_enabled,
    )


@router.post("/mfa/activate", summary="Confirm TOTP code and enable MFA on account")
async def activate_mfa(
    payload: MfaActivateRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, bool]:
    if not principal.user.mfa_secret_encrypted:
        raise DPHAppException(
            code="MFA_NOT_INITIALIZED",
            message="Call /auth/mfa/setup before activating MFA.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    secret = decrypt_mfa_secret(principal.user.mfa_secret_encrypted)
    if not verify_totp_code(secret, payload.totp_code):
        raise DPHAppException(
            code="INVALID_MFA_CODE",
            message="Provided 6-digit authenticator code is invalid.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    principal.user.mfa_enabled = True
    await record_audit_event(
        session,
        action="auth.mfa_activated",
        resource_type="user",
        resource_id=str(principal.user.id),
        actor_user_id=principal.user.id,
        request=request,
    )
    await session.commit()
    return {"mfa_enabled": True}


@router.post(
    "/mfa/verify",
    response_model=TokenBundleResponse,
    summary="Complete MFA login challenge and issue session tokens",
)
async def verify_mfa_challenge(
    payload: MfaVerifyChallengeRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TokenBundleResponse:
    try:
        decoded = decode_signed_jwt(payload.mfa_challenge_token, expected_type="mfa_challenge")
        user_id = uuid.UUID(str(decoded["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise DPHAppException(
            code="INVALID_MFA_CHALLENGE",
            message="MFA challenge token is invalid or expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = await session.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if user is None or not user.mfa_enabled or not user.mfa_secret_encrypted:
        raise DPHAppException(
            code="MFA_NOT_ACTIVE",
            message="MFA is not active for this account.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    secret = decrypt_mfa_secret(user.mfa_secret_encrypted)
    if not verify_totp_code(secret, payload.totp_code):
        raise DPHAppException(
            code="INVALID_MFA_CODE",
            message="Invalid authenticator code.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user.last_login_at = datetime.now(timezone.utc)
    bundle = await _mint_session_tokens(session, user=user, request=request)
    await record_audit_event(
        session,
        action="auth.mfa_login_success",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        request=request,
    )
    await session.commit()
    return bundle


@router.post(
    "/refresh",
    response_model=TokenBundleResponse,
    summary="Rotate refresh token with replay detection",
)
async def refresh_session(
    payload: RefreshTokenRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TokenBundleResponse:
    now = datetime.now(timezone.utc)
    token_hash = hash_opaque_token(payload.refresh_token)
    stored = await session.scalar(
        select(RefreshTokenSession).where(RefreshTokenSession.token_hash == token_hash)
    )
    if stored is None:
        raise DPHAppException(
            code="INVALID_REFRESH_TOKEN",
            message="Refresh token is invalid.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if stored.revoked_at is not None:
        # Token family theft / replay defense: revoke entire family immediately
        await session.execute(
            update(RefreshTokenSession)
            .where(
                RefreshTokenSession.family_id == stored.family_id,
                RefreshTokenSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await record_audit_event(
            session,
            action="auth.refresh_token_replay_revoked_family",
            resource_type="user",
            resource_id=str(stored.user_id),
            actor_user_id=stored.user_id,
            request=request,
        )
        await session.commit()
        raise DPHAppException(
            code="REFRESH_TOKEN_REUSE_DETECTED",
            message="Refresh token was already used; session family revoked for security.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if _as_utc(stored.expires_at) < now:
        raise DPHAppException(
            code="REFRESH_TOKEN_EXPIRED",
            message="Refresh token has expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user = await session.scalar(
        select(User).where(User.id == stored.user_id, User.deleted_at.is_(None))
    )
    if user is None or user.account_status != AccountStatus.ACTIVE.value:
        raise DPHAppException(
            code="ACCOUNT_NOT_ACTIVE",
            message="User account is not active.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    stored.revoked_at = now
    bundle = await _mint_session_tokens(
        session, user=user, request=request, family_id=stored.family_id
    )
    await session.commit()
    return bundle


@router.post("/logout", summary="Revoke refresh token session")
async def logout(
    payload: RefreshTokenRequest,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    token_hash = hash_opaque_token(payload.refresh_token)
    stored = await session.scalar(
        select(RefreshTokenSession).where(RefreshTokenSession.token_hash == token_hash)
    )
    if stored and stored.revoked_at is None:
        stored.revoked_at = datetime.now(timezone.utc)
        await session.commit()
    return {"status": "logged_out"}


@router.post("/verify-email/confirm", summary="Verify email address using 6-digit OTP")
async def confirm_email_verification(
    payload: OtpConfirmRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, bool]:
    await _consume_otp(
        session,
        user_id=principal.user.id,
        purpose=OneTimeTokenPurpose.EMAIL_VERIFICATION,
        raw_code=payload.code,
    )
    principal.user.is_email_verified = True
    await record_audit_event(
        session,
        action="auth.email_verified",
        resource_type="user",
        resource_id=str(principal.user.id),
        actor_user_id=principal.user.id,
        request=request,
    )
    await session.commit()
    return {"is_email_verified": True}


@router.post("/verify-phone/confirm", summary="Verify phone number using 6-digit OTP")
async def confirm_phone_verification(
    payload: OtpConfirmRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, bool]:
    await _consume_otp(
        session,
        user_id=principal.user.id,
        purpose=OneTimeTokenPurpose.PHONE_VERIFICATION,
        raw_code=payload.code,
    )
    principal.user.is_phone_verified = True
    await record_audit_event(
        session,
        action="auth.phone_verified",
        resource_type="user",
        resource_id=str(principal.user.id),
        actor_user_id=principal.user.id,
        request=request,
    )
    await session.commit()
    return {"is_phone_verified": True}


@router.post("/password/change", summary="Change authenticated user password")
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    if not verify_password(payload.current_password, principal.user.password_hash):
        raise DPHAppException(
            code="INVALID_CURRENT_PASSWORD",
            message="Current password is incorrect.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise DPHAppException(
            code="WEAK_PASSWORD",
            message=str(exc),
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    principal.user.password_hash = hash_password(payload.new_password)
    await session.execute(
        update(RefreshTokenSession)
        .where(
            RefreshTokenSession.user_id == principal.user.id,
            RefreshTokenSession.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await record_audit_event(
        session,
        action="auth.password_changed",
        resource_type="user",
        resource_id=str(principal.user.id),
        actor_user_id=principal.user.id,
        request=request,
    )
    await session.commit()
    return {"status": "password_updated"}


@router.post("/password-reset/request", summary="Request password reset code")
async def request_password_reset(
    payload: PasswordResetRequestPayload,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, object]:
    normalized = _normalize_email(payload.email)
    user = await session.scalar(
        select(User).where(User.email == normalized, User.deleted_at.is_(None))
    )
    sandbox_code: str | None = None
    if user is not None:
        sandbox_code = await _issue_otp(
            session, user_id=user.id, purpose=OneTimeTokenPurpose.PASSWORD_RESET
        )
        await notification_outbox.send_verification_message(
            channel="email",
            recipient=user.email,
            subject="Diaspora Project Hub Password Reset",
            template="password_reset_otp",
        )
        await session.commit()

    settings = get_settings()
    res: dict[str, object] = {
        "status": "If an account matches that email, a reset code has been dispatched."
    }
    if settings.ENVIRONMENT in {"development", "test"} and sandbox_code:
        res["sandbox_reset_code"] = sandbox_code
    return res


@router.post("/password-reset/confirm", summary="Reset password using one-time code")
async def confirm_password_reset(
    payload: PasswordResetConfirmPayload,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise DPHAppException(
            code="WEAK_PASSWORD",
            message=str(exc),
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    normalized = _normalize_email(payload.email)
    user = await session.scalar(
        select(User).where(User.email == normalized, User.deleted_at.is_(None))
    )
    if user is None:
        raise DPHAppException(
            code="INVALID_OR_EXPIRED_VERIFICATION_CODE",
            message="The verification code is invalid or has expired.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    await _consume_otp(
        session,
        user_id=user.id,
        purpose=OneTimeTokenPurpose.PASSWORD_RESET,
        raw_code=payload.reset_code,
    )
    user.password_hash = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None

    await session.execute(
        update(RefreshTokenSession)
        .where(
            RefreshTokenSession.user_id == user.id,
            RefreshTokenSession.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await record_audit_event(
        session,
        action="auth.password_reset_completed",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        request=request,
    )
    await session.commit()
    return {"status": "password_reset_complete"}


@router.post(
    "/step-up",
    response_model=StepUpTokenResponse,
    summary="Issue 5-minute step-up confirmation token for sensitive actions",
)
async def issue_step_up_token(
    payload: StepUpConfirmRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> StepUpTokenResponse:
    verified = False
    if principal.user.mfa_enabled and principal.user.mfa_secret_encrypted and payload.totp_code:
        secret = decrypt_mfa_secret(principal.user.mfa_secret_encrypted)
        verified = verify_totp_code(secret, payload.totp_code)
    elif payload.password:
        verified = verify_password(payload.password, principal.user.password_hash)

    if not verified:
        raise DPHAppException(
            code="STEP_UP_VERIFICATION_FAILED",
            message="Valid current password or MFA code is required to confirm this sensitive action.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    token = create_signed_jwt(
        subject_user_id=principal.user.id,
        roles=sorted(principal.roles),
        token_type="step_up",
        expires_minutes=5,
    )
    return StepUpTokenResponse(step_up_token=token, expires_in_seconds=300)
