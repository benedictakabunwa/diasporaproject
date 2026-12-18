"""Phase 5 schema: Double-Entry Accounting Ledger, FX Rate Snapshots, Payment Instructions,
Partner References, Invoices, Receipts, and Reconciliations.

Revision ID: 0005_financial_ledger_and_payments
Revises: 0004_property_construction_documents
Create Date: 2026-12-17 18:48:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_financial_ledger_and_payments"
down_revision: str | None = "0004_property_construction_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    op.create_table(
        "financial_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("account_code", sa.String(length=80), nullable=False),
        sa.Column("account_type", sa.String(length=48), nullable=False),
        sa.Column("normal_side", sa.String(length=8), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_financial_accounts_project_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_financial_accounts"),
        sa.UniqueConstraint("account_code", name="uq_financial_accounts_account_code"),
        sa.UniqueConstraint(
            "project_id", "account_type", "currency_code", name="uq_fin_accounts_proj_type_curr"
        ),
    )
    op.create_index("ix_financial_accounts_project_id", "financial_accounts", ["project_id"])

    op.create_table(
        "exchange_rate_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("base_currency", sa.String(length=3), nullable=False),
        sa.Column("quote_currency", sa.String(length=3), nullable=False),
        sa.Column("exchange_rate", sa.Numeric(precision=19, scale=8), nullable=False),
        sa.Column("rate_source", sa.String(length=80), nullable=False),
        sa.Column("is_sandbox_rate", sa.Boolean(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_exchange_rate_snapshots"),
    )
    op.create_index("ix_fx_snapshots_pair", "exchange_rate_snapshots", ["base_currency", "quote_currency"])

    op.create_table(
        "ledger_transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("transaction_type", sa.String(length=48), nullable=False),
        sa.Column("reference_type", sa.String(length=48), nullable=False),
        sa.Column("reference_id", sa.String(length=64), nullable=False),
        sa.Column("reverses_transaction_id", sa.Uuid(), nullable=True),
        sa.Column("exchange_rate_snapshot_id", sa.Uuid(), nullable=True),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False),
        sa.Column("posted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["exchange_rate_snapshot_id"],
            ["exchange_rate_snapshots.id"],
            name="fk_ledger_tx_fx_snapshot_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["posted_by_user_id"],
            ["users.id"],
            name="fk_ledger_tx_posted_by_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_ledger_tx_project_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reverses_transaction_id"],
            ["ledger_transactions.id"],
            name="fk_ledger_tx_reverses_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ledger_transactions"),
        sa.UniqueConstraint("idempotency_key", name="uq_ledger_tx_idempotency_key"),
    )
    op.create_index("ix_ledger_tx_project_created", "ledger_transactions", ["project_id", "created_at"])

    op.create_table(
        "ledger_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("transaction_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("entry_side", sa.String(length=8), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_ledger_entries_positive_entry_amount"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["financial_accounts.id"],
            name="fk_ledger_entries_account_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["ledger_transactions.id"],
            name="fk_ledger_entries_transaction_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ledger_entries"),
    )
    op.create_index(
        "ix_ledger_entries_account_created", "ledger_entries", ["account_id", "created_at"]
    )
    op.create_index("ix_ledger_entries_transaction_id", "ledger_entries", ["transaction_id"])

    op.create_table(
        "payment_instructions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("milestone_id", sa.Uuid(), nullable=False),
        sa.Column("beneficiary_user_id", sa.Uuid(), nullable=False),
        sa.Column("authorized_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("instruction_number", sa.String(length=48), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("partner_reference", sa.String(length=120), nullable=True),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("submitted_to_partner_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_or_reversal_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["authorized_by_user_id"],
            ["users.id"],
            name="fk_payment_instructions_authorized_by_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["beneficiary_user_id"],
            ["users.id"],
            name="fk_payment_instructions_beneficiary_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["milestone_id"],
            ["project_milestones.id"],
            name="fk_payment_instructions_milestone_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_payment_instructions_project_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment_instructions"),
        sa.UniqueConstraint("idempotency_key", name="uq_payment_instructions_idempotency_key"),
        sa.UniqueConstraint("instruction_number", name="uq_payment_instructions_number"),
    )
    op.create_index(
        "ix_payment_instructions_project_status", "payment_instructions", ["project_id", "status"]
    )

    op.create_table(
        "payment_references",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("payment_instruction_id", sa.Uuid(), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("partner_reference", sa.String(length=120), nullable=False),
        sa.Column("provider_event_id", sa.String(length=120), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("webhook_signature_verified", sa.Boolean(), nullable=False),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["payment_instruction_id"],
            ["payment_instructions.id"],
            name="fk_payment_references_instruction_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment_references"),
        sa.UniqueConstraint("provider_event_id", name="uq_payment_references_event_id"),
    )
    op.create_index(
        "ix_payment_references_instruction_id", "payment_references", ["payment_instruction_id"]
    )

    op.create_table(
        "invoices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("milestone_id", sa.Uuid(), nullable=True),
        sa.Column("issued_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("invoice_number", sa.String(length=48), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("vault_document_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["issued_by_user_id"], ["users.id"], name="fk_invoices_issued_by_id", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["milestone_id"],
            ["project_milestones.id"],
            name="fk_invoices_milestone_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name="fk_invoices_project_id", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["vault_document_id"],
            ["documents.id"],
            name="fk_invoices_vault_doc_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_invoices"),
        sa.UniqueConstraint("invoice_number", name="uq_invoices_invoice_number"),
    )
    op.create_index("ix_invoices_project_id", "invoices", ["project_id"])

    op.create_table(
        "receipts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("payment_instruction_id", sa.Uuid(), nullable=False),
        sa.Column("receipt_number", sa.String(length=48), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("partner_reference", sa.String(length=120), nullable=False),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["payment_instruction_id"],
            ["payment_instructions.id"],
            name="fk_receipts_instruction_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name="fk_receipts_project_id", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_receipts"),
        sa.UniqueConstraint("payment_instruction_id", name="uq_receipts_instruction_id"),
        sa.UniqueConstraint("receipt_number", name="uq_receipts_receipt_number"),
    )

    op.create_table(
        "reconciliations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("payment_instruction_id", sa.Uuid(), nullable=False),
        sa.Column("reconciled_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("statement_reference", sa.String(length=120), nullable=False),
        sa.Column("statement_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("ledger_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("variance_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False),
        sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["payment_instruction_id"],
            ["payment_instructions.id"],
            name="fk_reconciliations_instruction_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_reconciliations_project_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reconciled_by_user_id"],
            ["users.id"],
            name="fk_reconciliations_reconciled_by_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reconciliations"),
    )
    op.create_index("ix_reconciliations_project_id", "reconciliations", ["project_id"])
    op.create_index("ix_reconciliations_status", "reconciliations", ["status"])

    if is_postgres:
        op.execute(
            """
            CREATE TRIGGER trg_ledger_transactions_immutable
            BEFORE UPDATE OR DELETE ON ledger_transactions
            FOR EACH ROW EXECUTE FUNCTION dph_prevent_immutable_modification();
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_ledger_entries_immutable
            BEFORE UPDATE OR DELETE ON ledger_entries
            FOR EACH ROW EXECUTE FUNCTION dph_prevent_immutable_modification();
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_receipts_immutable
            BEFORE UPDATE OR DELETE ON receipts
            FOR EACH ROW EXECUTE FUNCTION dph_prevent_immutable_modification();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_receipts_immutable ON receipts;")
        op.execute("DROP TRIGGER IF EXISTS trg_ledger_entries_immutable ON ledger_entries;")
        op.execute("DROP TRIGGER IF EXISTS trg_ledger_transactions_immutable ON ledger_transactions;")

    op.drop_table("reconciliations")
    op.drop_table("receipts")
    op.drop_table("invoices")
    op.drop_table("payment_references")
    op.drop_table("payment_instructions")
    op.drop_table("ledger_entries")
    op.drop_table("ledger_transactions")
    op.drop_table("exchange_rate_snapshots")
    op.drop_table("financial_accounts")
