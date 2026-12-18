"""Phase 6 relational models:
1. Project-Scoped Messaging (`conversations`, `messages` with Private Vault attachments)
2. Notification Centre & Announcements (`notifications`, `announcements`)
3. Structured Dispute Resolution (`disputes`, `dispute_responses`, `dispute_evidence`)

Security & Integrity Rules (Sections 12 & 13):
- Private Document Vault attachments (`attachment_document_id`, `document_id`) never expose
  public URLs and always go through RBAC-audited expiring download links.
- Dispute history (`dispute_responses`, `dispute_evidence`) and `messages` are append-only
  to preserve an indisputable audit trail.
- Family Observers retain strictly read-only visibility and cannot post messages or file disputes.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ConversationType(str, Enum):
    PROJECT_GENERAL = "project_general"
    DISPUTE_THREAD = "dispute_thread"
    SUPPORT_ESCALATION = "support_escalation"


class NotificationCategory(str, Enum):
    MESSAGE = "message"
    MILESTONE = "milestone"
    INSPECTION = "inspection"
    PAYMENT = "payment"
    DISPUTE = "dispute"
    VERIFICATION = "verification"
    ANNOUNCEMENT = "announcement"
    PROJECT = "project"


class NotificationChannel(str, Enum):
    IN_APP = "in_app"
    EMAIL = "email"
    PUSH = "push"
    SMS = "sms"


class DisputeCategory(str, Enum):
    QUALITY_DEFECT = "quality_defect"
    DELAY = "delay"
    PAYMENT_DISCREPANCY = "payment_discrepancy"
    PROPERTY_TITLE = "property_title"
    PROFESSIONAL_CONDUCT = "professional_conduct"
    CONTRACT_BREACH = "contract_breach"
    OTHER = "other"


class DisputeSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class DisputeStatus(str, Enum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    AWAITING_RESPONSE = "awaiting_response"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    CLOSED = "closed"


class DisputeResolutionOutcome(str, Enum):
    UPHELD_INVESTOR = "upheld_investor"
    UPHELD_PROFESSIONAL = "upheld_professional"
    COMPROMISE_SETTLEMENT = "compromise_settlement"
    WITHDRAWN = "withdrawn"
    DISMISSED = "dismissed"


class Conversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Project-scoped communication thread connecting Investor, Professionals, and Ops."""

    __tablename__ = "conversations"
    __table_args__ = (
        Index("ix_conversations_project_updated", "project_id", "updated_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    conversation_type: Mapped[str] = mapped_column(
        String(32), default=ConversationType.PROJECT_GENERAL.value, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    messages: Mapped[list[Message]] = relationship(
        back_populates="conversation",
        order_by="Message.created_at",
    )


class Message(UUIDPrimaryKeyMixin, Base):
    """Immutable message within a project conversation with optional Private Vault file."""

    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_conversation_created", "conversation_id", "created_at"),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    sender_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    is_system_event: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Notification(UUIDPrimaryKeyMixin, Base):
    """In-app notification record paired with multi-channel adapter dispatch metadata."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_unread_created", "user_id", "is_read", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    action_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    channels_dispatched: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    delivery_status: Mapped[str] = mapped_column(
        String(32), default="sandbox_dispatched", nullable=False
    )
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class Announcement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Platform-wide or country-scoped administrative announcement."""

    __tablename__ = "announcements"

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    target_country_iso: Mapped[str | None] = mapped_column(String(2), nullable=True, index=True)
    target_role_slug: Mapped[str | None] = mapped_column(String(48), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="info", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class Dispute(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured dispute intake, escalation, and operations resolution record."""

    __tablename__ = "disputes"
    __table_args__ = (
        Index("ix_disputes_project_status", "project_id", "status"),
    )

    dispute_number: Mapped[str] = mapped_column(
        String(48), unique=True, nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    raised_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_milestones.id", ondelete="SET NULL"), nullable=True
    )
    payment_instruction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_instructions.id", ondelete="SET NULL"), nullable=True
    )
    subject_professional_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_officer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    category: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(24), default=DisputeSeverity.MEDIUM.value, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=DisputeStatus.OPEN.value, nullable=False, index=True
    )
    hold_project_payouts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    escalated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    escalation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    resolution_outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    financial_action_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    responses: Mapped[list[DisputeResponse]] = relationship(
        back_populates="dispute",
        order_by="DisputeResponse.created_at",
    )
    evidence_items: Mapped[list[DisputeEvidence]] = relationship(
        back_populates="dispute",
        order_by="DisputeEvidence.created_at",
    )


class DisputeResponse(UUIDPrimaryKeyMixin, Base):
    """Append-only party response or operations intervention entry on a Dispute."""

    __tablename__ = "dispute_responses"

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disputes.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    author_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    author_role_context: Mapped[str] = mapped_column(String(48), nullable=False)
    response_type: Mapped[str] = mapped_column(String(32), default="party_response", nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    dispute: Mapped[Dispute] = relationship(back_populates="responses")


class DisputeEvidence(UUIDPrimaryKeyMixin, Base):
    """Append-only Private Document Vault evidence attached to a Dispute."""

    __tablename__ = "dispute_evidence"

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disputes.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False
    )
    evidence_note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    dispute: Mapped[Dispute] = relationship(back_populates="evidence_items")
