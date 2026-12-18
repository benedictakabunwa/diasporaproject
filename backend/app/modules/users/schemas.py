"""Pydantic v2 schemas for User Profiles, KYC submissions, and Family Observer delegation."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ScopedRoleItem(BaseModel):
    role: str
    scope_project_id: str


class UserMeResponse(BaseModel):
    user_id: str
    email: str
    phone_number: str | None
    first_name: str
    last_name: str
    country_of_residence_iso: str
    nationality_iso: str
    preferred_language: str
    timezone: str
    is_email_verified: bool
    is_phone_verified: bool
    mfa_enabled: bool
    account_status: str
    kyc_verification_status: str
    roles: list[str]
    project_scoped_roles: list[ScopedRoleItem]
    is_read_only_observer: bool


class UpdateUserProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    country_of_residence_iso: str | None = Field(default=None, min_length=2, max_length=2)
    nationality_iso: str | None = Field(default=None, min_length=2, max_length=2)
    preferred_language: str | None = Field(default=None, min_length=2, max_length=10)
    timezone: str | None = Field(default=None, min_length=2, max_length=64)


class SubmitKycRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identity_document_type: str = Field(
        min_length=2,
        max_length=64,
        description="e.g. International Passport, NIN Slip, Driver Licence, Residence Permit",
    )
    identity_document_reference: str = Field(min_length=4, max_length=128)
    liveness_selfie_reference: str | None = Field(default=None, max_length=128)


class VerificationTimelineRecordDto(BaseModel):
    from_status: str | None
    to_status: str
    provider_name: str
    is_sandbox: bool
    notes: str
    created_at: str


class VerificationRequestSummaryDto(BaseModel):
    request_id: str
    subject_type: str
    status: str
    provider_adapter: str
    is_sandbox: bool
    review_notes: str | None
    created_at: str
    records: list[VerificationTimelineRecordDto]


class GrantFamilyObserverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observer_email: EmailStr
    scope_project_id: str = Field(
        description="UUID of the project the Family Observer is granted read-only visibility into."
    )
