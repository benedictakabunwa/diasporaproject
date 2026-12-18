"""Phase 5 relational models:
1. Double-Entry Accounting Ledger (`financial_accounts`, `ledger_transactions`, `ledger_entries`)
2. Multi-Currency FX Snapshots (`exchange_rate_snapshots`)
3. 8-Stage Milestone Payment Orchestration (`payment_instructions`, `payment_references`)
4. Commercial Evidence & Reconciliation (`invoices`, `receipts`, `reconciliations`)

Strict Monetary Rules (Sections 9 & 16):
- Every monetary column uses `Numeric(19, 4)` paired with ISO 4217 `currency_code` (`String(3)`).
- Floating-point types are strictly prohibited.
- `ledger_transactions` and `ledger_entries` are immutable append-only tables; corrections
  are recorded exclusively via compensating reversal transactions (`reverses_transaction_id`).
- Simulated/sandbox transactions explicitly carry `is_sandbox = True`.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin


class FinancialAccountType(str, Enum):
    PARTNER_CUSTODY_MIRROR = "partner_custody_mirror"
    PROJECT_FUNDING_EQUITY = "project_funding_equity"
    MILESTONE_PAYABLE_AUTHORIZED = "milestone_payable_authorized"


class EntrySide(str, Enum):
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class LedgerTransactionType(str, Enum):
    PARTNER_FUNDING_CONFIRMED = "partner_funding_confirmed"
    MILESTONE_PAYMENT_AUTHORIZED = "milestone_payment_authorized"
    PARTNER_DISBURSEMENT_SETTLED = "partner_disbursement_settled"
    PAYMENT_REVERSAL = "payment_reversal"
    INVESTOR_REFUND = "investor_refund"


class PaymentInstructionStatus(str, Enum):
    """Stages 5–8 of Section 9's 8-stage milestone payment workflow
    (following Stages 1–4 on `ProjectMilestone`: work_submitted -> inspected ->
    inspection_approved -> investor_approved).
    """

    PAYMENT_AUTHORIZED = "payment_authorized"                 # Stage 5
    INSTRUCTION_SUBMITTED = "instruction_submitted"           # Stage 6
    PAYMENT_CONFIRMED = "payment_confirmed"                   # Stage 7
    RECONCILED = "reconciled"                                 # Stage 8
    FAILED = "failed"
    REVERSED = "reversed"


class ReconciliationStatus(str, Enum):
    MATCHED = "matched"
    EXCEPTION_FLAGGED = "exception_flagged"
    RESOLVED = "resolved"


class FinancialAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Project-and-currency-scoped double-entry ledger account (never mixes currencies)."""

    __tablename__ = "financial_accounts"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "account_type", "currency_code", name="uq_fin_accounts_proj_type_curr"
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    account_code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    account_type: Mapped[str] = mapped_column(String(48), nullable=False)
    normal_side: Mapped[str] = mapped_column(String(8), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    entries: Mapped[list[LedgerEntry]] = relationship(back_populates="account")


class ExchangeRateSnapshot(UUIDPrimaryKeyMixin, Base):
    """Append-only FX rate record for multi-currency visibility without mixing ledger balances."""

    __tablename__ = "exchange_rate_snapshots"

    base_currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    quote_currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(19, 8), nullable=False)
    rate_source: Mapped[str] = mapped_column(String(80), nullable=False)
    is_sandbox_rate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class LedgerTransaction(UUIDPrimaryKeyMixin, Base):
    """Immutable double-entry journal transaction header."""

    __tablename__ = "ledger_transactions"
    __table_args__ = (
        Index("ix_ledger_tx_project_created", "project_id", "created_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(120), unique=True, nullable=False, index=True
    )
    transaction_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    reference_type: Mapped[str] = mapped_column(String(48), nullable=False)
    reference_id: Mapped[str] = mapped_column(String(64), nullable=False)

    reverses_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ledger_transactions.id", ondelete="RESTRICT"), nullable=True
    )
    exchange_rate_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("exchange_rate_snapshots.id", ondelete="RESTRICT"), nullable=True
    )

    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    posted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    entries: Mapped[list[LedgerEntry]] = relationship(
        back_populates="transaction",
        cascade="all, delete-orphan",
        order_by="LedgerEntry.created_at",
    )


class LedgerEntry(UUIDPrimaryKeyMixin, Base):
    """Immutable double-entry journal debit or credit line."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint("amount > 0", name="positive_entry_amount"),
        Index("ix_ledger_entries_account_created", "account_id", "created_at"),
    )

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ledger_transactions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("financial_accounts.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    entry_side: Mapped[str] = mapped_column(String(8), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    transaction: Mapped[LedgerTransaction] = relationship(back_populates="entries")
    account: Mapped[FinancialAccount] = relationship(back_populates="entries")


class PaymentInstruction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Authorized payment instruction linking an Investor-approved Milestone to a Licensed Partner."""

    __tablename__ = "payment_instructions"
    __table_args__ = (
        Index("ix_payment_instructions_project_status", "project_id", "status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    milestone_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("project_milestones.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    beneficiary_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    authorized_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(120), unique=True, nullable=False, index=True
    )
    instruction_number: Mapped[str] = mapped_column(
        String(48), unique=True, nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)

    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    partner_reference: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    status: Mapped[str] = mapped_column(
        String(40), default=PaymentInstructionStatus.PAYMENT_AUTHORIZED.value, nullable=False
    )
    submitted_to_partner_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_or_reversal_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    references: Mapped[list[PaymentReference]] = relationship(
        back_populates="instruction", cascade="all, delete-orphan"
    )


class PaymentReference(UUIDPrimaryKeyMixin, Base):
    """External banking/payment partner event & webhook reference tracker."""

    __tablename__ = "payment_references"

    payment_instruction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_instructions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    partner_reference: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    provider_event_id: Mapped[str] = mapped_column(
        String(120), unique=True, nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    webhook_signature_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    instruction: Mapped[PaymentInstruction] = relationship(back_populates="references")


class Invoice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Professional invoice linked to a project milestone and optional Private Vault PDF."""

    __tablename__ = "invoices"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_milestones.id", ondelete="SET NULL"), nullable=True
    )
    issued_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    invoice_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="submitted", nullable=False)
    vault_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )


class Receipt(UUIDPrimaryKeyMixin, Base):
    """Immutable payment confirmation receipt (explicitly flagged `is_sandbox` in sandbox mode)."""

    __tablename__ = "receipts"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    payment_instruction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_instructions.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
        index=True,
    )
    receipt_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    partner_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class Reconciliation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Financial Officer reconciliation matching Ledger / PaymentInstruction against Partner Statement."""

    __tablename__ = "reconciliations"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    payment_instruction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_instructions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    reconciled_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    statement_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    statement_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    ledger_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    variance_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=ReconciliationStatus.MATCHED.value, nullable=False, index=True
    )
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reconciled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
