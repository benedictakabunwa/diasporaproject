"""Phase 1 foundational relational models: Geography, Country Config, RBAC, Settings, Audit."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Country(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Supported African operating country (Nigeria `NG` initial market)."""

    __tablename__ = "countries"

    iso_code: Mapped[str] = mapped_column(String(2), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    default_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    phone_dial_code: Mapped[str] = mapped_column(String(10), nullable=False)
    default_timezone: Mapped[str] = mapped_column(String(64), default="Africa/Lagos", nullable=False)
    default_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    states: Mapped[list[State]] = relationship(back_populates="country", cascade="all, delete-orphan")
    configuration: Mapped[CountryConfiguration | None] = relationship(
        back_populates="country", uselist=False, cascade="all, delete-orphan"
    )


class State(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """First-level administrative division (e.g., Lagos, Abuja FCT, Rivers, Ogun)."""

    __tablename__ = "states"
    __table_args__ = (UniqueConstraint("country_id", "code", name="uq_states_country_code"),)

    country_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    country: Mapped[Country] = relationship(back_populates="states")
    cities: Mapped[list[City]] = relationship(back_populates="state", cascade="all, delete-orphan")


class City(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """City or Local Government Area within a State."""

    __tablename__ = "cities"

    state_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("states.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    state: Mapped[State] = relationship(back_populates="cities")


class CountryConfiguration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable country-specific regulatory, currency, licensing, and provider rules."""

    __tablename__ = "country_configurations"

    country_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    supported_currencies: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    payment_providers: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    kyc_providers: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    property_verification_rules: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    professional_licensing_bodies: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    tax_rules: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    compliance_rules: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    country: Mapped[Country] = relationship(back_populates="configuration")


class Role(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """RBAC Role definition supporting all 18 initial DPH roles."""

    __tablename__ = "roles"

    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_read_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_system_role: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    role_permissions: Mapped[list[RolePermission]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )


class Permission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Granular API capability permission (e.g. `milestone:approve`, `payment:authorize`)."""

    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(96), unique=True, nullable=False, index=True)
    module: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    role_permissions: Mapped[list[RolePermission]] = relationship(
        back_populates="permission", cascade="all, delete-orphan"
    )


class RolePermission(UUIDPrimaryKeyMixin, Base):
    """Many-to-many join linking Roles to granular Permissions."""

    __tablename__ = "role_permissions"
    __table_args__ = (
        UniqueConstraint("role_id", "permission_id", name="uq_role_permissions_pair"),
    )

    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    permission_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    role: Mapped[Role] = relationship(back_populates="role_permissions")
    permission: Mapped[Permission] = relationship(back_populates="role_permissions")


class SystemSetting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Global platform configuration and safety flags (e.g., `live_payments_enabled`)."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Append-only system, compliance, and administrative audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_resource_created", "resource_type", "resource_id", "created_at"),
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(80), nullable=False)
    old_values: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
