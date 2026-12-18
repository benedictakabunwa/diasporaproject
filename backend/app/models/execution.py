"""Phase 4 relational models:
1. Private Document Vault (Documents, Versions, Append-Only Access Logs)
2. MVP 1 — Properties, Property Documents & 4-Tier Property Due Diligence Verifications
3. MVP 2 — Construction Bills of Quantities (BOQ), Progress Updates, Milestones,
   Milestone Submissions, Independent Inspections (with Versioning/Reinspection), and Defect Findings.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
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
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class DocumentCategory(str, Enum):
    IDENTITY_DOCUMENT = "identity_document"
    PROFESSIONAL_QUALIFICATION = "professional_qualification"
    PROPERTY_TITLE_DOCUMENT = "property_title_document"
    SURVEY_DOCUMENT = "survey_document"
    LEGAL_OPINION = "legal_opinion"
    ARCHITECTURAL_DRAWING = "architectural_drawing"
    ENGINEERING_DRAWING = "engineering_drawing"
    BILL_OF_QUANTITIES = "bill_of_quantities"
    CONTRACT = "contract"
    INVOICE = "invoice"
    RECEIPT = "receipt"
    INSPECTION_REPORT = "inspection_report"
    PROJECT_PHOTOGRAPH = "project_photograph"
    PROJECT_VIDEO = "project_video"
    COMPLETION_CERTIFICATE = "completion_certificate"
    BUSINESS_REGISTRATION_DOCUMENT = "business_registration_document"


class DocumentAccessScope(str, Enum):
    PRIVATE_OWNER = "private_owner"
    PROJECT_MEMBERS = "project_members"
    ADMIN_ONLY = "admin_only"


class MalwareScanStatus(str, Enum):
    PENDING = "pending"
    CLEAN = "clean"
    INFECTED = "infected"


class EvidenceStage(str, Enum):
    """Orthogonal 4-tier epistemology mandated by Section 7.A."""

    DOCUMENT_UPLOADED = "document_uploaded"
    CHECK_REQUESTED = "check_requested"
    CHECK_COMPLETED = "check_completed"
    INDEPENDENTLY_CONFIRMED = "independently_confirmed"


class RiskClassification(str, Enum):
    UNASSESSED = "unassessed"
    LOW = "low"
    MODERATE = "moderate"
    ELEVATED = "elevated"
    HIGH_DO_NOT_PROCEED = "high_do_not_proceed"


class PropertyAcquisitionStatus(str, Enum):
    SOURCED = "sourced"
    DUE_DILIGENCE_IN_PROGRESS = "due_diligence_in_progress"
    DUE_DILIGENCE_COMPLETED = "due_diligence_completed"
    INVESTOR_APPROVED = "investor_approved"
    INVESTOR_REJECTED = "investor_rejected"


class PropertyVerificationType(str, Enum):
    TITLE_DOCUMENT_REVIEW = "title_document_review"
    LAND_REGISTRY_SEARCH = "land_registry_search"
    OWNERSHIP_HISTORY_CHECK = "ownership_history_check"
    ENCUMBRANCE_CHECK = "encumbrance_check"
    SURVEY_AND_BOUNDARY_CHARTING = "survey_and_boundary_charting"
    PHYSICAL_SITE_INSPECTION = "physical_site_inspection"
    QUALIFIED_LEGAL_OPINION = "qualified_legal_opinion"


class MilestoneStatus(str, Enum):
    """Pre-payment milestone stages feeding into Phase 5's 8-stage payment engine."""

    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    WORK_SUBMITTED = "work_submitted"
    INSPECTION_SCHEDULED = "inspection_scheduled"
    INSPECTED_DEFECTS_NOTED = "inspected_defects_noted"
    INSPECTION_APPROVED = "inspection_approved"
    INVESTOR_APPROVED = "investor_approved"
    PAYMENT_AUTHORIZED = "payment_authorized"
    PAYMENT_CONFIRMED = "payment_confirmed"


class InspectionOutcome(str, Enum):
    SCHEDULED = "scheduled"
    APPROVED = "approved"
    REJECTED_CORRECTIONS_REQUIRED = "rejected_corrections_required"
    REINSPECTION_REQUIRED = "reinspection_required"


class DefectSeverity(str, Enum):
    OBSERVATION = "observation"
    MINOR_DEFECT = "minor_defect"
    MAJOR_DEFECT = "major_defect"
    CRITICAL_SAFETY_DEFECT = "critical_safety_defect"


# ==============================================================================
# 1. PRIVATE DOCUMENT VAULT (Section 11)
# ==============================================================================


class Document(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Private document metadata container — never exposed via public bucket URLs."""

    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_project_category", "project_id", "category"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    access_scope: Mapped[str] = mapped_column(
        String(32), default=DocumentAccessScope.PROJECT_MEMBERS.value, nullable=False
    )
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="uploaded_unverified", nullable=False
    )
    retention_policy_tag: Mapped[str] = mapped_column(
        String(48), default="statutory_7_years", nullable=False
    )

    versions: Mapped[list[DocumentVersion]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentVersion.version_number",
    )


class DocumentVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable versioned binary record stored in private storage with malware scan status."""

    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_document_versions_num"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    private_storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(200), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)

    malware_scan_status: Mapped[str] = mapped_column(
        String(24), default=MalwareScanStatus.PENDING.value, nullable=False
    )
    malware_scan_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    is_sandbox_scan: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    document: Mapped[Document] = relationship(back_populates="versions")


class DocumentAccessLog(UUIDPrimaryKeyMixin, Base):
    """Append-only audit trail recording every expiring presigned download link issuance."""

    __tablename__ = "document_access_logs"

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    accessed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    token_jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


# ==============================================================================
# 2. MVP 1: LAND & PROPERTY ACQUISITION AND DUE DILIGENCE (Section 7.A)
# ==============================================================================


class Property(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Candidate land or property parcel undergoing structured due diligence on a Project."""

    __tablename__ = "properties"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    property_code: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    country_iso: Mapped[str] = mapped_column(String(2), default="NG", nullable=False)
    state_code: Mapped[str] = mapped_column(String(16), nullable=False)
    city_or_locality: Mapped[str] = mapped_column(String(120), nullable=False)
    address_or_plot_description: Mapped[str] = mapped_column(Text, nullable=False)
    land_area_sqm: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)

    claimed_title_type: Mapped[str] = mapped_column(String(120), nullable=False)
    seller_or_vendor_name: Mapped[str | None] = mapped_column(String(180), nullable=True)

    asking_price_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)

    overall_risk_classification: Mapped[str] = mapped_column(
        String(32), default=RiskClassification.UNASSESSED.value, nullable=False
    )
    acquisition_status: Mapped[str] = mapped_column(
        String(40), default=PropertyAcquisitionStatus.SOURCED.value, nullable=False, index=True
    )
    investor_decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    investor_decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    property_documents: Mapped[list[PropertyDocument]] = relationship(
        back_populates="property_record", cascade="all, delete-orphan"
    )
    verifications: Mapped[list[PropertyVerification]] = relationship(
        back_populates="property_record",
        cascade="all, delete-orphan",
        order_by="PropertyVerification.created_at",
    )


class PropertyDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Links a Private Vault Document to a Property with explicit 4-tier evidence stage."""

    __tablename__ = "property_documents"

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    document_role: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_stage: Mapped[str] = mapped_column(
        String(36), default=EvidenceStage.DOCUMENT_UPLOADED.value, nullable=False
    )
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    property_record: Mapped[Property] = relationship(back_populates="property_documents")


class PropertyVerification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured legal, registry, encumbrance, survey, or physical check on a Property.

    Separates `evidence_stage` (uploaded -> requested -> completed -> independently_confirmed)
    from `finding_outcome` and `risk_classification`. Never fabricates registry confirmations.
    """

    __tablename__ = "property_verifications"
    __table_args__ = (
        Index("ix_property_verifications_prop_type", "property_id", "verification_type"),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    verification_type: Mapped[str] = mapped_column(String(48), nullable=False)
    assigned_specialist_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_specialist_role: Mapped[str] = mapped_column(String(48), nullable=False)
    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    evidence_stage: Mapped[str] = mapped_column(
        String(36), default=EvidenceStage.CHECK_REQUESTED.value, nullable=False
    )
    finding_outcome: Mapped[str] = mapped_column(String(48), default="pending", nullable=False)
    risk_classification: Mapped[str] = mapped_column(
        String(32), default=RiskClassification.UNASSESSED.value, nullable=False
    )

    registry_or_charting_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    findings_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    legal_or_technical_opinion: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_document_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by_officer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    property_record: Mapped[Property] = relationship(back_populates="verifications")


# ==============================================================================
# 3. MVP 2: CONSTRUCTION BOQs, MILESTONES, PROGRESS & INDEPENDENT INSPECTIONS
# ==============================================================================


class BillOfQuantities(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured multi-section Bill of Quantities (BOQ) using exact Decimal arithmetic."""

    __tablename__ = "bills_of_quantities"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_proposals.id", ondelete="SET NULL"), nullable=True
    )
    prepared_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reference_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)

    # [{section_name, items: [{item_code, description, material_spec, unit, quantity, unit_rate, amount}]}]
    sections_and_items: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    contingency_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), default=Decimal("0.0000"), nullable=False
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), default=Decimal("0.0000"), nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    status: Mapped[str] = mapped_column(String(32), default="submitted", nullable=False)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProjectMilestone(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured project deliverable milestone with mandatory independent inspection gate."""

    __tablename__ = "project_milestones"
    __table_args__ = (
        UniqueConstraint("project_id", "sequence_number", name="uq_project_milestones_seq"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    requires_independent_inspection: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(40), default=MilestoneStatus.PLANNED.value, nullable=False, index=True
    )
    last_submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    inspection_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    investor_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    investor_approval_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    submissions: Mapped[list[MilestoneSubmission]] = relationship(
        back_populates="milestone",
        cascade="all, delete-orphan",
        order_by="MilestoneSubmission.submission_number",
    )


class MilestoneSubmission(UUIDPrimaryKeyMixin, Base):
    """Work-completion claim submitted by an assigned Contractor or Project Manager."""

    __tablename__ = "milestone_submissions"

    milestone_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("project_milestones.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    submission_number: Mapped[int] = mapped_column(Integer, nullable=False)
    completion_notes: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_document_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    milestone: Mapped[ProjectMilestone] = relationship(back_populates="submissions")


class ProjectProgressUpdate(UUIDPrimaryKeyMixin, Base):
    """Chronological site progress report with photographs/videos."""

    __tablename__ = "project_progress_updates"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_milestones.id", ondelete="SET NULL"), nullable=True
    )
    author_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    headline: Mapped[str] = mapped_column(String(180), nullable=False)
    progress_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    narrative_report: Mapped[str] = mapped_column(Text, nullable=False)
    media_document_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class Inspection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Independent physical inspection report supporting versioning, defects, and reinspection."""

    __tablename__ = "inspections"
    __table_args__ = (
        Index("ix_inspections_project_milestone", "project_id", "milestone_id"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("project_milestones.id", ondelete="SET NULL"), nullable=True, index=True
    )
    property_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True
    )
    parent_inspection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("inspections.id", ondelete="SET NULL"), nullable=True
    )
    inspection_round: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    inspector_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    conducted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    recorded_location_text: Mapped[str] = mapped_column(String(255), nullable=False)
    gps_consented: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gps_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    gps_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)

    overall_outcome: Mapped[str] = mapped_column(
        String(40), default=InspectionOutcome.SCHEDULED.value, nullable=False
    )
    executive_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendations: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_and_report_document_ids: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )

    findings: Mapped[list[InspectionFinding]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )


class InspectionFinding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured defect or technical observation logged within an Inspection."""

    __tablename__ = "inspection_findings"

    inspection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_category: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(32), default=DefectSeverity.MINOR_DEFECT.value, nullable=False
    )
    defect_description: Mapped[str] = mapped_column(Text, nullable=False)
    corrective_action_required: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_document_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    inspection: Mapped[Inspection] = relationship(back_populates="findings")
