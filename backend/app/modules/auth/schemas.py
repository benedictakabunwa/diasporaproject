"""Pydantic v2 request and response schemas for Authentication, OTPs, and MFA."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

SELF_REGISTRABLE_PROFESSIONAL_ROLES = frozenset(
    {
        "professional",
        "project_manager",
        "contractor",
        "property_lawyer",
        "land_surveyor",
        "architect",
        "engineer",
        "quantity_surveyor",
        "independent_inspector",
    }
)


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    phone_number: str | None = Field(default=None, min_length=7, max_length=24)
    password: str = Field(min_length=12, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    country_of_residence_iso: str = Field(min_length=2, max_length=2)
    nationality_iso: str = Field(min_length=2, max_length=2)
    account_type: Literal["investor", "professional"] = "investor"
    professional_capabilities: list[str] = Field(default_factory=list)


class SandboxOtpPreview(BaseModel):
    """Explicitly flagged development-only OTP preview; omitted in staging & production."""

    is_sandbox_preview: bool = True
    email_otp: str | None = None
    phone_otp: str | None = None


class RegisterResponse(BaseModel):
    user_id: str
    email: str
    assigned_roles: list[str]
    is_email_verified: bool
    is_phone_verified: bool
    kyc_verification_status: str
    sandbox_otp_preview: SandboxOtpPreview | None = None


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenBundleResponse(BaseModel):
    mfa_required: bool = False
    mfa_challenge_token: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in_seconds: int | None = None
    roles: list[str] = Field(default_factory=list)


class MfaVerifyChallengeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mfa_challenge_token: str
    totp_code: str = Field(min_length=6, max_length=8)


class MfaSetupResponse(BaseModel):
    provisioning_uri: str
    manual_entry_key: str
    mfa_enabled: bool


class MfaActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    totp_code: str = Field(min_length=6, max_length=8)


class RefreshTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(min_length=20)


class OtpConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=12)


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str
    new_password: str = Field(min_length=12, max_length=128)


class PasswordResetRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class PasswordResetConfirmPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    reset_code: str = Field(min_length=6, max_length=12)
    new_password: str = Field(min_length=12, max_length=128)


class StepUpConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str | None = None
    totp_code: str | None = None


class StepUpTokenResponse(BaseModel):
    step_up_token: str
    expires_in_seconds: int
