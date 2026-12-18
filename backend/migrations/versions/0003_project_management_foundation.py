"""Phase 3 schema: Project Categories, Requests, Projects, Lifecycle Transitions,
Locations, Members, Proposals, Quotations, Budgets, and Versioned Contracts.

Revision ID: 0003_project_management_foundation
Revises: 0002_auth_users_verification
Create Date: 2026-12-17 18:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_project_management_foundation"
down_revision: str | None = "0002_auth_users_verification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    op.create_table(
        "project_categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("mvp_stage", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("requirements_schema", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_project_categories"),
        sa.UniqueConstraint("slug", name="uq_project_categories_slug"),
    )
    op.create_index("ix_project_categories_slug", "project_categories", ["slug"], unique=True)
    op.create_index("ix_project_categories_is_active", "project_categories", ["is_active"])

    op.create_table(
        "project_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("investor_user_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("country_iso", sa.String(length=2), nullable=False),
        sa.Column("state_code", sa.String(length=16), nullable=False),
        sa.Column("city_or_locality", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("scope_summary", sa.Text(), nullable=False),
        sa.Column("specific_requirements", sa.JSON(), nullable=False),
        sa.Column("estimated_budget_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("desired_timeline_months", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["project_categories.id"],
            name="fk_project_requests_category_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["investor_user_id"],
            ["users.id"],
            name="fk_project_requests_investor_user_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name="fk_project_requests_reviewed_by_user_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_requests"),
    )
    op.create_index(
        "ix_project_requests_investor_status",
        "project_requests",
        ["investor_user_id", "status"],
    )
    op.create_index("ix_project_requests_category_id", "project_requests", ["category_id"])
    op.create_index("ix_project_requests_country_iso", "project_requests", ["country_iso"])

    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_code", sa.String(length=32), nullable=False),
        sa.Column("project_request_id", sa.Uuid(), nullable=True),
        sa.Column("investor_user_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("country_iso", sa.String(length=2), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["project_categories.id"],
            name="fk_projects_category_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["investor_user_id"],
            ["users.id"],
            name="fk_projects_investor_user_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_request_id"],
            ["project_requests.id"],
            name="fk_projects_project_request_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_projects"),
        sa.UniqueConstraint("project_code", name="uq_projects_project_code"),
        sa.UniqueConstraint("project_request_id", name="uq_projects_project_request_id"),
    )
    op.create_index("ix_projects_project_code", "projects", ["project_code"], unique=True)
    op.create_index("ix_projects_investor_status", "projects", ["investor_user_id", "status"])
    op.create_index("ix_projects_country_status", "projects", ["country_iso", "status"])

    op.create_table(
        "project_status_transitions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("from_status", sa.String(length=40), nullable=True),
        sa.Column("to_status", sa.String(length=40), nullable=False),
        sa.Column("notes_or_evidence", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_project_status_transitions_actor_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_project_status_transitions_project_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_status_transitions"),
    )
    op.create_index(
        "ix_project_status_transitions_project_id",
        "project_status_transitions",
        ["project_id"],
    )

    op.create_table(
        "project_locations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("country_iso", sa.String(length=2), nullable=False),
        sa.Column("state_code", sa.String(length=16), nullable=False),
        sa.Column("city_or_locality", sa.String(length=120), nullable=False),
        sa.Column("address_or_plot_hint", sa.String(length=255), nullable=True),
        sa.Column("gps_latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("gps_longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_project_locations_project_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_locations"),
        sa.UniqueConstraint("project_id", name="uq_project_locations_project_id"),
    )

    op.create_table(
        "project_members",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_role", sa.String(length=64), nullable=False),
        sa.Column("assignment_status", sa.String(length=32), nullable=False),
        sa.Column("scope_of_responsibility", sa.Text(), nullable=False),
        sa.Column("is_read_only", sa.Boolean(), nullable=False),
        sa.Column("can_approve_payments", sa.Boolean(), nullable=False),
        sa.Column("assigned_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_project_members_assigned_by_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_project_members_project_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_project_members_user_id", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_members"),
        sa.UniqueConstraint(
            "project_id", "user_id", "assigned_role", name="uq_project_members_user_role"
        ),
    )
    op.create_index("ix_project_members_project_id", "project_members", ["project_id"])
    op.create_index("ix_project_members_user_id", "project_members", ["user_id"])

    op.create_table(
        "project_proposals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("professional_profile_id", sa.Uuid(), nullable=False),
        sa.Column("submitted_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("proposed_role", sa.String(length=64), nullable=False),
        sa.Column("executive_summary", sa.String(length=240), nullable=False),
        sa.Column("approach_and_deliverables", sa.Text(), nullable=False),
        sa.Column("estimated_duration_days", sa.Integer(), nullable=False),
        sa.Column("total_quoted_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("investor_decision_notes", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["professional_profile_id"],
            ["professional_profiles.id"],
            name="fk_project_proposals_prof_profile_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_project_proposals_project_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_user_id"],
            ["users.id"],
            name="fk_project_proposals_submitted_by_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_proposals"),
    )
    op.create_index(
        "ix_project_proposals_project_status",
        "project_proposals",
        ["project_id", "status"],
    )

    op.create_table(
        "quotations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("reference_number", sa.String(length=48), nullable=False),
        sa.Column("subtotal_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("validity_days", sa.Integer(), nullable=False),
        sa.Column("line_items", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["proposal_id"],
            ["project_proposals.id"],
            name="fk_quotations_proposal_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_quotations"),
        sa.UniqueConstraint("proposal_id", name="uq_quotations_proposal_id"),
        sa.UniqueConstraint("reference_number", name="uq_quotations_reference_number"),
    )

    op.create_table(
        "project_budgets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("baseline_ceiling_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("total_allocated_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("total_committed_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("total_disbursed_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_project_budgets_approved_by_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_project_budgets_project_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_budgets"),
        sa.UniqueConstraint("project_id", name="uq_project_budgets_project_id"),
    )

    op.create_table(
        "budget_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("budget_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=True),
        sa.Column("cost_category", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("allocated_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("committed_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("disbursed_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["budget_id"],
            ["project_budgets.id"],
            name="fk_budget_items_budget_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["proposal_id"],
            ["project_proposals.id"],
            name="fk_budget_items_proposal_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_budget_items"),
    )
    op.create_index("ix_budget_items_budget_id", "budget_items", ["budget_id"])

    op.create_table(
        "contracts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=True),
        sa.Column("professional_user_id", sa.Uuid(), nullable=False),
        sa.Column("contract_number", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("contract_value", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("current_version_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=48), nullable=False),
        sa.Column("professional_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("investor_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["professional_user_id"],
            ["users.id"],
            name="fk_contracts_professional_user_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name="fk_contracts_project_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["proposal_id"],
            ["project_proposals.id"],
            name="fk_contracts_proposal_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_contracts"),
        sa.UniqueConstraint("contract_number", name="uq_contracts_contract_number"),
    )
    op.create_index("ix_contracts_project_status", "contracts", ["project_id", "status"])

    op.create_table(
        "contract_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("contract_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("scope_and_deliverables", sa.Text(), nullable=False),
        sa.Column("payment_terms_summary", sa.Text(), nullable=False),
        sa.Column("document_vault_reference", sa.String(length=160), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("professional_signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("investor_signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["contract_id"],
            ["contracts.id"],
            name="fk_contract_versions_contract_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_contract_versions_created_by_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_contract_versions"),
        sa.UniqueConstraint("contract_id", "version_number", name="uq_contract_versions_num"),
    )
    op.create_index("ix_contract_versions_contract_id", "contract_versions", ["contract_id"])

    if is_postgres:
        op.execute(
            """
            CREATE TRIGGER trg_project_status_transitions_immutable
            BEFORE UPDATE OR DELETE ON project_status_transitions
            FOR EACH ROW EXECUTE FUNCTION dph_prevent_immutable_modification();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_project_status_transitions_immutable ON project_status_transitions;"
        )

    op.drop_table("contract_versions")
    op.drop_table("contracts")
    op.drop_table("budget_items")
    op.drop_table("project_budgets")
    op.drop_table("quotations")
    op.drop_table("project_proposals")
    op.drop_table("project_members")
    op.drop_table("project_locations")
    op.drop_table("project_status_transitions")
    op.drop_table("projects")
    op.drop_table("project_requests")
    op.drop_table("project_categories")
