"""Phase 2 schema: Users, Profiles, UserRoles, Refresh Sessions, OTPs, Professionals, Verification Workflows.

Revision ID: 0002_auth_users_verification
Revises: 0001_initial_foundation
Create Date: 2026-12-17 13:50:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_auth_users_verification"
down_revision: str | None = "0001_initial_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_email_verified", sa.Boolean(), nullable=False),
        sa.Column("is_phone_verified", sa.Boolean(), nullable=False),
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False),
        sa.Column("mfa_secret_encrypted", sa.String(length=255), nullable=True),
        sa.Column("account_status", sa.String(length=32), nullable=False),
        sa.Column("kyc_verification_status", sa.String(length=32), nullable=False),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("phone_number", name="uq_users_phone_number"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_phone_number", "users", ["phone_number"], unique=True)
    op.create_index("ix_users_account_status", "users", ["account_status"])
    op.create_index("ix_users_kyc_verification_status", "users", ["kyc_verification_status"])

    op.create_table(
        "user_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("country_of_residence_iso", sa.String(length=2), nullable=False),
        sa.Column("nationality_iso", sa.String(length=2), nullable=False),
        sa.Column("preferred_language", sa.String(length=10), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("identity_document_type", sa.String(length=64), nullable=True),
        sa.Column("identity_document_reference", sa.String(length=128), nullable=True),
        sa.Column("liveness_check_reference", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_profiles_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_profiles"),
        sa.UniqueConstraint("user_id", name="uq_user_profiles_user_id"),
    )
    op.create_index("ix_user_profiles_user_id", "user_profiles", ["user_id"], unique=True)

    op.create_table(
        "user_roles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("scope_project_id", sa.Uuid(), nullable=True),
        sa.Column("granted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["granted_by_user_id"],
            ["users.id"],
            name="fk_user_roles_granted_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name="fk_user_roles_role_id_roles", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_roles_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_roles"),
        sa.UniqueConstraint(
            "user_id", "role_id", "scope_project_id", name="uq_user_roles_assignment"
        ),
    )
    op.create_index("ix_user_roles_user_id", "user_roles", ["user_id"])
    op.create_index("ix_user_roles_role_id", "user_roles", ["role_id"])
    op.create_index("ix_user_roles_scope_project_id", "user_roles", ["scope_project_id"])

    op.create_table(
        "refresh_token_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_refresh_token_sessions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_token_sessions"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_token_sessions_token_hash"),
    )
    op.create_index("ix_refresh_token_sessions_user_id", "refresh_token_sessions", ["user_id"])
    op.create_index(
        "ix_refresh_token_sessions_token_hash",
        "refresh_token_sessions",
        ["token_hash"],
        unique=True,
    )
    op.create_index("ix_refresh_token_sessions_family_id", "refresh_token_sessions", ["family_id"])

    op.create_table(
        "one_time_verification_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(length=48), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_one_time_verification_tokens_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_one_time_verification_tokens"),
    )
    op.create_index(
        "ix_one_time_verification_tokens_code_hash",
        "one_time_verification_tokens",
        ["code_hash"],
    )
    op.create_index(
        "ix_otvt_user_purpose", "one_time_verification_tokens", ["user_id", "purpose"]
    )

    op.create_table(
        "professional_categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("requires_regulatory_licence", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_professional_categories"),
        sa.UniqueConstraint("slug", name="uq_professional_categories_slug"),
    )
    op.create_index(
        "ix_professional_categories_slug", "professional_categories", ["slug"], unique=True
    )

    op.create_table(
        "professional_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("business_name", sa.String(length=180), nullable=True),
        sa.Column("business_registration_number", sa.String(length=80), nullable=True),
        sa.Column("headline", sa.String(length=180), nullable=False),
        sa.Column("bio", sa.Text(), nullable=False),
        sa.Column("years_of_experience", sa.Integer(), nullable=False),
        sa.Column("service_country_iso", sa.String(length=2), nullable=False),
        sa.Column("service_states", sa.JSON(), nullable=False),
        sa.Column("service_categories", sa.JSON(), nullable=False),
        sa.Column("portfolio_entries", sa.JSON(), nullable=False),
        sa.Column("professional_references", sa.JSON(), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_professional_profiles_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_professional_profiles_verified_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_professional_profiles"),
        sa.UniqueConstraint("user_id", name="uq_professional_profiles_user_id"),
    )
    op.create_index(
        "ix_professional_profiles_user_id", "professional_profiles", ["user_id"], unique=True
    )
    op.create_index(
        "ix_professional_profiles_verification_status",
        "professional_profiles",
        ["verification_status"],
    )

    op.create_table(
        "professional_qualifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("professional_profile_id", sa.Uuid(), nullable=False),
        sa.Column("institution", sa.String(length=180), nullable=False),
        sa.Column("qualification_title", sa.String(length=180), nullable=False),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("document_reference", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["professional_profile_id"],
            ["professional_profiles.id"],
            name="fk_prof_qualifications_profile_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_professional_qualifications"),
    )
    op.create_index(
        "ix_professional_qualifications_profile_id",
        "professional_qualifications",
        ["professional_profile_id"],
    )

    op.create_table(
        "professional_licences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("professional_profile_id", sa.Uuid(), nullable=False),
        sa.Column("regulatory_body", sa.String(length=80), nullable=False),
        sa.Column("association_name", sa.String(length=160), nullable=True),
        sa.Column("licence_number", sa.String(length=100), nullable=False),
        sa.Column("issued_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("document_reference", sa.String(length=160), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["professional_profile_id"],
            ["professional_profiles.id"],
            name="fk_prof_licences_profile_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_professional_licences"),
    )
    op.create_index(
        "ix_professional_licences_profile_id",
        "professional_licences",
        ["professional_profile_id"],
    )
    op.create_index(
        "ix_professional_licences_regulatory_body",
        "professional_licences",
        ["regulatory_body"],
    )

    op.create_table(
        "verification_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("subject_type", sa.String(length=48), nullable=False),
        sa.Column("subject_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("provider_adapter", sa.String(length=64), nullable=False),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False),
        sa.Column("submitted_evidence", sa.JSON(), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name="fk_verification_requests_reviewed_by_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_verification_requests_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_verification_requests"),
    )
    op.create_index("ix_verification_requests_user_id", "verification_requests", ["user_id"])
    op.create_index(
        "ix_verification_requests_subject_type", "verification_requests", ["subject_type"]
    )
    op.create_index(
        "ix_verification_requests_status_created",
        "verification_requests",
        ["status", "created_at"],
    )

    op.create_table(
        "verification_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("verification_request_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_verification_records_actor_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["verification_request_id"],
            ["verification_requests.id"],
            name="fk_verification_records_request_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_verification_records"),
    )
    op.create_index(
        "ix_verification_records_request_id",
        "verification_records",
        ["verification_request_id"],
    )

    if is_postgres:
        # Verification history records are also append-only for regulatory auditability
        op.execute(
            """
            CREATE TRIGGER trg_verification_records_immutable
            BEFORE UPDATE OR DELETE ON verification_records
            FOR EACH ROW EXECUTE FUNCTION dph_prevent_immutable_modification();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_verification_records_immutable ON verification_records;")

    op.drop_table("verification_records")
    op.drop_table("verification_requests")
    op.drop_table("professional_licences")
    op.drop_table("professional_qualifications")
    op.drop_table("professional_profiles")
    op.drop_table("professional_categories")
    op.drop_table("one_time_verification_tokens")
    op.drop_table("refresh_token_sessions")
    op.drop_table("user_roles")
    op.drop_table("user_profiles")
    op.drop_table("users")
