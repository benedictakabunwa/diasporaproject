"""Phase 2 relational models: Users, Profiles, UserRoles, Sessions/OTPs, Professionals, Verification."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class AccountStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    LOCKED = "locked"


class VerificationStatus(str, Enum):
    """Distinct multi-stage verification levels mandated by Section 6."""

    UNSUBMITTED = "unsubmitted"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"
    EXPIRED = "expired"


class OneTimeTokenPurpose(str, Enum):
    EMAIL_VERIFICATION = "email_verification"
    PHONE_VERIFICATION = "phone_verification"
    PASSWORD_RESET = "password_reset"


class VerificationSubjectType(str, Enum):
    INVESTOR_KYC = "investor_kyc"
    PROFESSIONAL_ONBOARDING = "professional_onboarding"
    PROFESSIONAL_LICENCE = "professional_licence"


class User(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Core authenticated platform principal across all 4 DPH applications."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    phone_number: Mapped[str | None] = mapped_column(
        String(32), unique=True, nullable=True, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_secret_encrypted: Mapped[str | None] = mapped_column(String(255), nullable=True)

    account_status: Mapped[str] = mapped_column(
        String(32), default=AccountStatus.ACTIVE.value, nullable=False, index=True
    )
    kyc_verification_status: Mapped[str] = mapped_column(
        String(32), default=VerificationStatus.UNSUBMITTED.value, nullable=False, index=True
    )

    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    profile: Mapped[UserProfile | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    user_roles: Mapped[list[UserRole]] = relationship(
        back_populates="user",
        foreign_keys="UserRole.user_id",
        cascade="all, delete-orphan",
    )
    professional_profile: Mapped[ProfessionalProfile | None] = relationship(
        back_populates="user",
        foreign_keys="ProfessionalProfile.user_id",
        uselist=False,
        cascade="all, delete-orphan",
    )


class UserProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Personal identity and residency profile for Investors, Observers, Professionals, and Staff."""

    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    country_of_residence_iso: Mapped[str] = mapped_column(String(2), nullable=False)
    nationality_iso: Mapped[str] = mapped_column(String(2), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)

    identity_document_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    identity_document_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    liveness_check_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)

    user: Mapped[User] = relationship(back_populates="profile")


class UserRole(UUIDPrimaryKeyMixin, Base):
    """Role assignment linking a User to a Role, optionally scoped to a specific Project."""

    __tablename__ = "user_roles"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "role_id", "scope_project_id", name="uq_user_roles_assignment"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    # Used for project-scoped delegation (especially read-only Family Observer authorization)
    scope_project_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    user: Mapped[User] = relationship(back_populates="user_roles", foreign_keys=[user_id])


class RefreshTokenSession(UUIDPrimaryKeyMixin, Base):
    """Rotating refresh token session supporting token-family replay revocation."""

    __tablename__ = "refresh_token_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    family_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class OneTimeVerificationToken(UUIDPrimaryKeyMixin, Base):
    """Hashed OTP / verification token for email verification, phone OTP, and password reset."""

    __tablename__ = "one_time_verification_tokens"
    __table_args__ = (
        Index("ix_otvt_user_purpose", "user_id", "purpose"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(String(48), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class ProfessionalCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Catalog of approved professional service disciplines."""

    __tablename__ = "professional_categories"

    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requires_regulatory_licence: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ProfessionalProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Service provider dossier, portfolio, locations, and Officer-controlled verification state."""

    __tablename__ = "professional_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    business_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    business_registration_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    headline: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    bio: Mapped[str] = mapped_column(Text, default="", nullable=False)
    years_of_experience: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    service_country_iso: Mapped[str] = mapped_column(String(2), default="NG", nullable=False)
    service_states: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    service_categories: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    portfolio_entries: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    professional_references: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )

    # CRITICAL RULE: Uploading documents sets `submitted`, NEVER `verified`.
    verification_status: Mapped[str] = mapped_column(
        String(32), default=VerificationStatus.SUBMITTED.value, nullable=False, index=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    user: Mapped[User] = relationship(back_populates="professional_profile", foreign_keys=[user_id])
    qualifications: Mapped[list[ProfessionalQualification]] = relationship(
        back_populates="professional_profile", cascade="all, delete-orphan"
    )
    licences: Mapped[list[ProfessionalLicence]] = relationship(
        back_populates="professional_profile", cascade="all, delete-orphan"
    )


class ProfessionalQualification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Academic or technical qualification submitted by a Professional."""

    __tablename__ = "professional_qualifications"

    professional_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("professional_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    institution: Mapped[str] = mapped_column(String(180), nullable=False)
    qualification_title: Mapped[str] = mapped_column(String(180), nullable=False)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    document_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)

    professional_profile: Mapped[ProfessionalProfile] = relationship(
        back_populates="qualifications"
    )


class ProfessionalLicence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Regulatory licence / professional association credential (e.g. NBA, SURCON, COREN, ARCON, NIQS)."""

    __tablename__ = "professional_licences"

    professional_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("professional_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    regulatory_body: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    association_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    licence_number: Mapped[str] = mapped_column(String(100), nullable=False)
    issued_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    document_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default=VerificationStatus.SUBMITTED.value, nullable=False
    )

    professional_profile: Mapped[ProfessionalProfile] = relationship(back_populates="licences")


class VerificationRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formal verification workflow case reviewed by Verification Officers."""

    __tablename__ = "verification_requests"
    __table_args__ = (
        Index("ix_verification_requests_status_created", "status", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    subject_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=VerificationStatus.SUBMITTED.value, nullable=False
    )

    provider_adapter: Mapped[str] = mapped_column(String(64), nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    submitted_evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    records: Mapped[list[VerificationRecord]] = relationship(
        back_populates="verification_request",
        cascade="all, delete-orphan",
        order_by="VerificationRecord.created_at",
    )


class VerificationRecord(UUIDPrimaryKeyMixin, Base):
    """Append-only chronological history of every verification status transition."""

    __tablename__ = "verification_records"

    verification_request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("verification_requests.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    verification_request: Mapped[VerificationRequest] = relationship(back_populates="records")
