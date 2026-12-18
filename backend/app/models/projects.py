"""Phase 3 relational models: Categories, Project Requests, Projects, Lifecycle History,
Locations, Project Members, Proposals, Quotations, Project Budgets, and Versioned Contracts.

Monetary Precision Rule: Every monetary column uses `Numeric(19, 4)` paired with explicit
ISO 4217 `currency_code` (`String(3)`). Floating-point types are strictly prohibited.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ProjectRequestStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED_FOR_PROPOSALS = "approved_for_proposals"
    REJECTED = "rejected"
    CONVERTED_TO_PROJECT = "converted_to_project"


class ProjectLifecycleStatus(str, Enum):
    """All 16 structured project lifecycle statuses mandated by Section 8."""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    AWAITING_PROPOSALS = "awaiting_proposals"
    PROPOSAL_RECEIVED = "proposal_received"
    AWAITING_APPROVAL = "awaiting_approval"
    CONTRACT_PREPARATION = "contract_preparation"
    AWAITING_FUNDING = "awaiting_funding"
    ACTIVE = "active"
    INSPECTION_PENDING = "inspection_pending"
    AWAITING_MILESTONE_APPROVAL = "awaiting_milestone_approval"
    PAYMENT_PROCESSING = "payment_processing"
    ON_HOLD = "on_hold"
    DISPUTED = "disputed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ProposalStatus(str, Enum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class AssignmentStatus(str, Enum):
    INVITED = "invited"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    REVOKED = "revoked"


class ContractStatus(str, Enum):
    DRAFT = "draft"
    AWAITING_PROFESSIONAL_ACCEPTANCE = "awaiting_professional_acceptance"
    AWAITING_INVESTOR_APPROVAL = "awaiting_investor_approval"
    EXECUTED = "executed"
    AMENDED = "amended"
    TERMINATED = "terminated"


class BudgetStatus(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    AMENDED = "amended"


class ProjectCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Extensible project category catalog (MVP 1 Land, MVP 2 Construction, Post-MVP Business)."""

    __tablename__ = "project_categories"

    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    mvp_stage: Mapped[str] = mapped_column(String(24), default="mvp_1", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    requirements_schema: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ProjectRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Investor's initial project execution request and requirements brief."""

    __tablename__ = "project_requests"
    __table_args__ = (
        Index("ix_project_requests_investor_status", "investor_user_id", "status"),
    )

    investor_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("project_categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    country_iso: Mapped[str] = mapped_column(String(2), default="NG", nullable=False, index=True)
    state_code: Mapped[str] = mapped_column(String(16), nullable=False)
    city_or_locality: Mapped[str] = mapped_column(String(120), nullable=False)

    title: Mapped[str] = mapped_column(String(180), nullable=False)
    scope_summary: Mapped[str] = mapped_column(Text, nullable=False)
    specific_requirements: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    estimated_budget_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), default="NGN", nullable=False)
    desired_timeline_months: Mapped[int | None] = mapped_column(Integer, nullable=True)

    status: Mapped[str] = mapped_column(
        String(40), default=ProjectRequestStatus.SUBMITTED.value, nullable=False, index=True
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Core Diaspora Project execution container and 16-state lifecycle workspace."""

    __tablename__ = "projects"
    __table_args__ = (
        Index("ix_projects_investor_status", "investor_user_id", "status"),
        Index("ix_projects_country_status", "country_iso", "status"),
    )

    project_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    project_request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_requests.id", ondelete="RESTRICT"), unique=True, nullable=True
    )
    investor_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("project_categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    country_iso: Mapped[str] = mapped_column(String(2), default="NG", nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), default="NGN", nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[str] = mapped_column(
        String(40),
        default=ProjectLifecycleStatus.AWAITING_PROPOSALS.value,
        nullable=False,
        index=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    location: Mapped[ProjectLocation | None] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    members: Mapped[list[ProjectMember]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    status_transitions: Mapped[list[ProjectStatusTransition]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectStatusTransition.created_at",
    )
    proposals: Mapped[list[ProjectProposal]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    budget: Mapped[ProjectBudget | None] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    contracts: Mapped[list[Contract]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProjectStatusTransition(UUIDPrimaryKeyMixin, Base):
    """Append-only chronological record of every project lifecycle transition."""

    __tablename__ = "project_status_transitions"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    notes_or_evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    project: Mapped[Project] = relationship(back_populates="status_transitions")


class ProjectLocation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured geographic site metadata for a Project."""

    __tablename__ = "project_locations"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    country_iso: Mapped[str] = mapped_column(String(2), nullable=False)
    state_code: Mapped[str] = mapped_column(String(16), nullable=False)
    city_or_locality: Mapped[str] = mapped_column(String(120), nullable=False)
    address_or_plot_hint: Mapped[str | None] = mapped_column(String(255), nullable=True)
    gps_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    gps_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)

    project: Mapped[Project] = relationship(back_populates="location")


class ProjectMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Assigned project participant (Investor, PM, Specialist, Inspector, or Family Observer)."""

    __tablename__ = "project_members"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "user_id", "assigned_role", name="uq_project_members_user_role"
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_role: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    assignment_status: Mapped[str] = mapped_column(
        String(32), default=AssignmentStatus.INVITED.value, nullable=False
    )
    scope_of_responsibility: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Family Observers strictly enforce is_read_only=True and can_approve_payments=False
    is_read_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_approve_payments: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    assigned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="members")


class ProjectProposal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Proposal submitted by a Verified Professional for a Project."""

    __tablename__ = "project_proposals"
    __table_args__ = (
        Index("ix_project_proposals_project_status", "project_id", "status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    professional_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("professional_profiles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    proposed_role: Mapped[str] = mapped_column(String(64), nullable=False)
    executive_summary: Mapped[str] = mapped_column(String(240), nullable=False)
    approach_and_deliverables: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_duration_days: Mapped[int] = mapped_column(Integer, nullable=False)

    total_quoted_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)

    status: Mapped[str] = mapped_column(
        String(32), default=ProposalStatus.SUBMITTED.value, nullable=False
    )
    investor_decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="proposals")
    quotation: Mapped[Quotation | None] = relationship(
        back_populates="proposal", uselist=False, cascade="all, delete-orphan"
    )


class Quotation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Itemised Decimal quotation attached to a ProjectProposal."""

    __tablename__ = "quotations"

    proposal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("project_proposals.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    reference_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), default=Decimal("0.0000"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    validity_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    # Validated Decimal-serialized line items: [{description, unit, quantity, unit_price, line_total}]
    line_items: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list, nullable=False)

    proposal: Mapped[ProjectProposal] = relationship(back_populates="quotation")


class ProjectBudget(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured financial budget envelope for a Project (single currency per ledger rule)."""

    __tablename__ = "project_budgets"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    baseline_ceiling_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    total_allocated_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), default=Decimal("0.0000"), nullable=False
    )
    total_committed_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), default=Decimal("0.0000"), nullable=False
    )
    total_disbursed_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), default=Decimal("0.0000"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=BudgetStatus.DRAFT.value, nullable=False
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="budget")
    items: Mapped[list[BudgetItem]] = relationship(
        back_populates="budget", cascade="all, delete-orphan"
    )


class BudgetItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Line-item cost allocation within a ProjectBudget."""

    __tablename__ = "budget_items"

    budget_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("project_budgets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_proposals.id", ondelete="SET NULL"), nullable=True
    )
    cost_category: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    committed_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), default=Decimal("0.0000"), nullable=False
    )
    disbursed_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), default=Decimal("0.0000"), nullable=False
    )
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)

    budget: Mapped[ProjectBudget] = relationship(back_populates="items")


class Contract(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formal agreement governing scope, deliverables, and payment terms between Investor and Professional."""

    __tablename__ = "contracts"
    __table_args__ = (
        Index("ix_contracts_project_status", "project_id", "status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_proposals.id", ondelete="SET NULL"), nullable=True
    )
    professional_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    contract_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    contract_value: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)

    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(48),
        default=ContractStatus.AWAITING_PROFESSIONAL_ACCEPTANCE.value,
        nullable=False,
    )
    professional_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    investor_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    project: Mapped[Project] = relationship(back_populates="contracts")
    versions: Mapped[list[ContractVersion]] = relationship(
        back_populates="contract",
        cascade="all, delete-orphan",
        order_by="ContractVersion.version_number",
    )


class ContractVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable versioned terms snapshot for a Contract."""

    __tablename__ = "contract_versions"
    __table_args__ = (
        UniqueConstraint("contract_id", "version_number", name="uq_contract_versions_num"),
    )

    contract_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contracts.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    scope_and_deliverables: Mapped[str] = mapped_column(Text, nullable=False)
    payment_terms_summary: Mapped[str] = mapped_column(Text, nullable=False)
    document_vault_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    professional_signed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    investor_signed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    contract: Mapped[Contract] = relationship(back_populates="versions")
