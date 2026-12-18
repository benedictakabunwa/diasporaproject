"""Phase 4 schema: Private Document Vault, Property Due Diligence, Bills of Quantities,
Project Milestones, Progress Updates, and Independent Inspections.

Revision ID: 0004_property_construction_documents
Revises: 0003_project_management_foundation
Create Date: 2026-12-17 18:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_property_construction_documents"
down_revision: str | None = "0003_project_management_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("access_scope", sa.String(length=32), nullable=False),
        sa.Column("current_version_number", sa.Integer(), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("retention_policy_tag", sa.String(length=48), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"], name="fk_documents_owner_user_id", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name="fk_documents_project_id", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_documents"),
    )
    op.create_index("ix_documents_project_category", "documents", ["project_id", "category"])
    op.create_index("ix_documents_owner_user_id", "documents", ["owner_user_id"])

    op.create_table(
        "document_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("private_storage_key", sa.String(length=255), nullable=False),
        sa.Column("original_filename", sa.String(length=200), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("malware_scan_status", sa.String(length=24), nullable=False),
        sa.Column("malware_scan_provider", sa.String(length=64), nullable=False),
        sa.Column("is_sandbox_scan", sa.Boolean(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_document_versions_document_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"],
            ["users.id"],
            name="fk_document_versions_uploaded_by_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_document_versions"),
        sa.UniqueConstraint("document_id", "version_number", name="uq_document_versions_num"),
        sa.UniqueConstraint("private_storage_key", name="uq_document_versions_storage_key"),
    )
    op.create_index("ix_document_versions_document_id", "document_versions", ["document_id"])

    op.create_table(
        "document_access_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("accessed_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("token_jti", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["accessed_by_user_id"],
            ["users.id"],
            name="fk_document_access_logs_user_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_document_access_logs_document_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_document_access_logs"),
        sa.UniqueConstraint("token_jti", name="uq_document_access_logs_token_jti"),
    )
    op.create_index("ix_document_access_logs_document_id", "document_access_logs", ["document_id"])

    op.create_table(
        "properties",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("property_code", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("country_iso", sa.String(length=2), nullable=False),
        sa.Column("state_code", sa.String(length=16), nullable=False),
        sa.Column("city_or_locality", sa.String(length=120), nullable=False),
        sa.Column("address_or_plot_description", sa.Text(), nullable=False),
        sa.Column("land_area_sqm", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("claimed_title_type", sa.String(length=120), nullable=False),
        sa.Column("seller_or_vendor_name", sa.String(length=180), nullable=True),
        sa.Column("asking_price_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("overall_risk_classification", sa.String(length=32), nullable=False),
        sa.Column("acquisition_status", sa.String(length=40), nullable=False),
        sa.Column("investor_decision_notes", sa.Text(), nullable=True),
        sa.Column("investor_decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name="fk_properties_project_id", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_properties"),
        sa.UniqueConstraint("property_code", name="uq_properties_property_code"),
    )
    op.create_index("ix_properties_project_id", "properties", ["project_id"])
    op.create_index("ix_properties_acquisition_status", "properties", ["acquisition_status"])

    op.create_table(
        "property_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("property_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("document_role", sa.String(length=64), nullable=False),
        sa.Column("evidence_stage", sa.String(length=36), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_property_documents_document_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
            name="fk_property_documents_property_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_property_documents"),
    )
    op.create_index("ix_property_documents_property_id", "property_documents", ["property_id"])

    op.create_table(
        "property_verifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("property_id", sa.Uuid(), nullable=False),
        sa.Column("verification_type", sa.String(length=48), nullable=False),
        sa.Column("assigned_specialist_user_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_specialist_role", sa.String(length=48), nullable=False),
        sa.Column("assigned_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_stage", sa.String(length=36), nullable=False),
        sa.Column("finding_outcome", sa.String(length=48), nullable=False),
        sa.Column("risk_classification", sa.String(length=32), nullable=False),
        sa.Column("registry_or_charting_reference", sa.String(length=160), nullable=True),
        sa.Column("findings_summary", sa.Text(), nullable=True),
        sa.Column("legal_or_technical_opinion", sa.Text(), nullable=True),
        sa.Column("evidence_document_ids", sa.JSON(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by_officer_user_id", sa.Uuid(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmation_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_prop_verifications_assigned_by_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_specialist_user_id"],
            ["users.id"],
            name="fk_prop_verifications_specialist_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_officer_user_id"],
            ["users.id"],
            name="fk_prop_verifications_confirmed_by_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
            name="fk_prop_verifications_property_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_property_verifications"),
    )
    op.create_index(
        "ix_property_verifications_prop_type",
        "property_verifications",
        ["property_id", "verification_type"],
    )

    op.create_table(
        "bills_of_quantities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=True),
        sa.Column("prepared_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("reference_number", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("sections_and_items", sa.JSON(), nullable=False),
        sa.Column("subtotal_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("contingency_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_boq_approved_by_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["prepared_by_user_id"],
            ["users.id"],
            name="fk_boq_prepared_by_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name="fk_boq_project_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["proposal_id"],
            ["project_proposals.id"],
            name="fk_boq_proposal_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bills_of_quantities"),
        sa.UniqueConstraint("reference_number", name="uq_boq_reference_number"),
    )
    op.create_index("ix_boq_project_id", "bills_of_quantities", ["project_id"])

    op.create_table(
        "project_milestones",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("scheduled_due_date", sa.Date(), nullable=True),
        sa.Column("allocated_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("requires_independent_inspection", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("last_submitted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("inspection_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("investor_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("investor_approval_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["last_submitted_by_user_id"],
            ["users.id"],
            name="fk_milestones_last_submitted_by_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_milestones_project_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_milestones"),
        sa.UniqueConstraint("project_id", "sequence_number", name="uq_project_milestones_seq"),
    )
    op.create_index("ix_project_milestones_project_id", "project_milestones", ["project_id"])

    op.create_table(
        "milestone_submissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("milestone_id", sa.Uuid(), nullable=False),
        sa.Column("submitted_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("submission_number", sa.Integer(), nullable=False),
        sa.Column("completion_notes", sa.Text(), nullable=False),
        sa.Column("evidence_document_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["milestone_id"],
            ["project_milestones.id"],
            name="fk_milestone_submissions_milestone_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_user_id"],
            ["users.id"],
            name="fk_milestone_submissions_submitted_by_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_milestone_submissions"),
    )
    op.create_index(
        "ix_milestone_submissions_milestone_id", "milestone_submissions", ["milestone_id"]
    )

    op.create_table(
        "project_progress_updates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("milestone_id", sa.Uuid(), nullable=True),
        sa.Column("author_user_id", sa.Uuid(), nullable=False),
        sa.Column("headline", sa.String(length=180), nullable=False),
        sa.Column("progress_percentage", sa.Integer(), nullable=False),
        sa.Column("narrative_report", sa.Text(), nullable=False),
        sa.Column("media_document_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["author_user_id"],
            ["users.id"],
            name="fk_progress_updates_author_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["milestone_id"],
            ["project_milestones.id"],
            name="fk_progress_updates_milestone_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_progress_updates_project_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_progress_updates"),
    )
    op.create_index("ix_progress_updates_project_id", "project_progress_updates", ["project_id"])

    op.create_table(
        "inspections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("milestone_id", sa.Uuid(), nullable=True),
        sa.Column("property_id", sa.Uuid(), nullable=True),
        sa.Column("parent_inspection_id", sa.Uuid(), nullable=True),
        sa.Column("inspection_round", sa.Integer(), nullable=False),
        sa.Column("inspector_user_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("conducted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_location_text", sa.String(length=255), nullable=False),
        sa.Column("gps_consented", sa.Boolean(), nullable=False),
        sa.Column("gps_latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("gps_longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("overall_outcome", sa.String(length=40), nullable=False),
        sa.Column("executive_summary", sa.Text(), nullable=True),
        sa.Column("recommendations", sa.Text(), nullable=True),
        sa.Column("media_and_report_document_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_inspections_assigned_by_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["inspector_user_id"],
            ["users.id"],
            name="fk_inspections_inspector_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["milestone_id"],
            ["project_milestones.id"],
            name="fk_inspections_milestone_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["parent_inspection_id"],
            ["inspections.id"],
            name="fk_inspections_parent_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_inspections_project_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
            name="fk_inspections_property_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inspections"),
    )
    op.create_index(
        "ix_inspections_project_milestone", "inspections", ["project_id", "milestone_id"]
    )

    op.create_table(
        "inspection_findings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("inspection_id", sa.Uuid(), nullable=False),
        sa.Column("item_category", sa.String(length=120), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("defect_description", sa.Text(), nullable=False),
        sa.Column("corrective_action_required", sa.Text(), nullable=True),
        sa.Column("is_resolved", sa.Boolean(), nullable=False),
        sa.Column("evidence_document_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["inspection_id"],
            ["inspections.id"],
            name="fk_inspection_findings_inspection_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inspection_findings"),
    )
    op.create_index("ix_inspection_findings_inspection_id", "inspection_findings", ["inspection_id"])

    if is_postgres:
        op.execute(
            """
            CREATE TRIGGER trg_document_access_logs_immutable
            BEFORE UPDATE OR DELETE ON document_access_logs
            FOR EACH ROW EXECUTE FUNCTION dph_prevent_immutable_modification();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_document_access_logs_immutable ON document_access_logs;")

    op.drop_table("inspection_findings")
    op.drop_table("inspections")
    op.drop_table("project_progress_updates")
    op.drop_table("milestone_submissions")
    op.drop_table("project_milestones")
    op.drop_table("bills_of_quantities")
    op.drop_table("property_verifications")
    op.drop_table("property_documents")
    op.drop_table("properties")
    op.drop_table("document_access_logs")
    op.drop_table("document_versions")
    op.drop_table("documents")
