"""MVP 1: Land & Property Acquisition and 4-Tier Due Diligence API (Section 7.A).

Strictly distinguishes:
1. `document_uploaded`
2. `check_requested`
3. `check_completed`
4. `independently_confirmed`
Never fabricates land registry confirmations or claims guaranteed fraud-free ownership.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_verification_reviewer,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.models.execution import (
    Document,
    EvidenceStage,
    Property,
    PropertyAcquisitionStatus,
    PropertyDocument,
    PropertyVerification,
    RiskClassification,
)
from app.models.foundation import Role
from app.models.identity import UserRole
from app.modules.projects.access import (
    ADMIN_SLUGS,
    format_decimal_4,
    load_project_with_relations,
    parse_positive_decimal_money,
    require_verified_professional,
    verify_project_owning_investor,
    verify_project_read_access,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["MVP 1 — Property Acquisition & Due Diligence"])

VERIFICATION_TYPE_REQUIRED_ROLE: dict[str, str] = {
    "title_document_review": SystemRole.PROPERTY_LAWYER.value,
    "land_registry_search": SystemRole.PROPERTY_LAWYER.value,
    "ownership_history_check": SystemRole.PROPERTY_LAWYER.value,
    "encumbrance_check": SystemRole.PROPERTY_LAWYER.value,
    "qualified_legal_opinion": SystemRole.PROPERTY_LAWYER.value,
    "survey_and_boundary_charting": SystemRole.LAND_SURVEYOR.value,
    "physical_site_inspection": SystemRole.INDEPENDENT_INSPECTOR.value,
}

RISK_SEVERITY_ORDER: dict[str, int] = {
    RiskClassification.UNASSESSED.value: 0,
    RiskClassification.LOW.value: 1,
    RiskClassification.MODERATE.value: 2,
    RiskClassification.ELEVATED.value: 3,
    RiskClassification.HIGH_DO_NOT_PROCEED.value: 4,
}


class CreatePropertyPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=4, max_length=180)
    state_code: str = Field(min_length=2, max_length=16)
    city_or_locality: str = Field(min_length=2, max_length=120)
    address_or_plot_description: str = Field(min_length=5, max_length=2000)
    land_area_sqm: str | None = Field(default=None, description="Decimal area in sqm, e.g. '650.00'")
    claimed_title_type: str = Field(min_length=3, max_length=120)
    seller_or_vendor_name: str | None = Field(default=None, max_length=180)
    asking_price_amount: str = Field(description="Exact decimal string in project currency")
    currency_code: str = Field(min_length=3, max_length=3)


class AttachPropertyDocumentPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    document_role: Literal[
        "title_deed",
        "survey_plan",
        "registry_search_extract",
        "encumbrance_certificate",
        "legal_opinion",
        "site_photograph",
    ]
    notes: str = Field(default="", max_length=1000)


class RequestPropertyVerificationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verification_type: Literal[
        "title_document_review",
        "land_registry_search",
        "ownership_history_check",
        "encumbrance_check",
        "survey_and_boundary_charting",
        "physical_site_inspection",
        "qualified_legal_opinion",
    ]
    assigned_specialist_user_id: str


class SubmitPropertyVerificationReportPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_outcome: Literal[
        "clear_no_adverse_findings",
        "caveats_requiring_remediation",
        "adverse_do_not_acquire",
        "registry_record_unavailable",
    ]
    risk_classification: Literal[
        "low",
        "moderate",
        "elevated",
        "high_do_not_proceed",
    ]
    registry_or_charting_reference: str | None = Field(default=None, max_length=160)
    findings_summary: str = Field(min_length=15, max_length=4000)
    legal_or_technical_opinion: str | None = Field(default=None, max_length=8000)
    evidence_document_ids: list[str] = Field(default_factory=list)


class OfficerConfirmPropertyCheckPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_notes: str = Field(min_length=10, max_length=2000)


class InvestorPropertyDecisionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["investor_approved", "investor_rejected"]
    decision_notes: str = Field(min_length=5, max_length=2000)


class PropertyDocumentDto(BaseModel):
    id: str
    document_id: str
    document_role: str
    evidence_stage: str
    notes: str


class PropertyVerificationDto(BaseModel):
    verification_id: str
    property_id: str
    verification_type: str
    assigned_specialist_user_id: str
    assigned_specialist_role: str
    evidence_stage: str
    finding_outcome: str
    risk_classification: str
    registry_or_charting_reference: str | None
    findings_summary: str | None
    legal_or_technical_opinion: str | None
    evidence_document_ids: list[str]
    completed_at: str | None
    confirmed_at: str | None
    confirmation_notes: str | None


class PropertyDetailDto(BaseModel):
    property_id: str
    project_id: str
    property_code: str
    title: str
    country_iso: str
    state_code: str
    city_or_locality: str
    address_or_plot_description: str
    land_area_sqm: str | None
    claimed_title_type: str
    seller_or_vendor_name: str | None
    asking_price_amount: str
    currency_code: str
    overall_risk_classification: str
    acquisition_status: str
    investor_decision_notes: str | None
    documents: list[PropertyDocumentDto]
    verifications: list[PropertyVerificationDto]


def _serialize_property(prop: Property) -> PropertyDetailDto:
    return PropertyDetailDto(
        property_id=str(prop.id),
        project_id=str(prop.project_id),
        property_code=prop.property_code,
        title=prop.title,
        country_iso=prop.country_iso,
        state_code=prop.state_code,
        city_or_locality=prop.city_or_locality,
        address_or_plot_description=prop.address_or_plot_description,
        land_area_sqm=f"{Decimal(prop.land_area_sqm):.2f}" if prop.land_area_sqm is not None else None,
        claimed_title_type=prop.claimed_title_type,
        seller_or_vendor_name=prop.seller_or_vendor_name,
        asking_price_amount=format_decimal_4(prop.asking_price_amount),
        currency_code=prop.currency_code,
        overall_risk_classification=prop.overall_risk_classification,
        acquisition_status=prop.acquisition_status,
        investor_decision_notes=prop.investor_decision_notes,
        documents=[
            PropertyDocumentDto(
                id=str(d.id),
                document_id=str(d.document_id),
                document_role=d.document_role,
                evidence_stage=d.evidence_stage,
                notes=d.notes,
            )
            for d in prop.property_documents
        ],
        verifications=[
            PropertyVerificationDto(
                verification_id=str(v.id),
                property_id=str(v.property_id),
                verification_type=v.verification_type,
                assigned_specialist_user_id=str(v.assigned_specialist_user_id),
                assigned_specialist_role=v.assigned_specialist_role,
                evidence_stage=v.evidence_stage,
                finding_outcome=v.finding_outcome,
                risk_classification=v.risk_classification,
                registry_or_charting_reference=v.registry_or_charting_reference,
                findings_summary=v.findings_summary,
                legal_or_technical_opinion=v.legal_or_technical_opinion,
                evidence_document_ids=v.evidence_document_ids,
                completed_at=v.completed_at.isoformat() if v.completed_at else None,
                confirmed_at=v.confirmed_at.isoformat() if v.confirmed_at else None,
                confirmation_notes=v.confirmation_notes,
            )
            for v in prop.verifications
        ],
    )


async def _reload_property(session: AsyncSession, property_id: uuid.UUID) -> Property:
    prop = await session.scalar(
        select(Property)
        .where(Property.id == property_id)
        .options(
            selectinload(Property.property_documents),
            selectinload(Property.verifications),
        )
        .execution_options(populate_existing=True)
    )
    if prop is None:
        raise DPHAppException(
            code="PROPERTY_NOT_FOUND",
            message="Property record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return prop


@router.post(
    "/projects/{project_id}/properties",
    response_model=PropertyDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Register a candidate land or property parcel on a project for due diligence",
)
async def create_project_property(
    project_id: uuid.UUID,
    payload: CreatePropertyPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PropertyDetailDto:
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    currency = payload.currency_code.upper()
    if currency != project.currency_code:
        raise DPHAppException(
            code="CURRENCY_MISMATCH",
            message=f"Property asking price currency ({currency}) must match project currency ({project.currency_code}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    asking_dec = parse_positive_decimal_money(payload.asking_price_amount, "asking_price_amount")
    area_dec: Decimal | None = None
    if payload.land_area_sqm is not None:
        area_dec = parse_positive_decimal_money(payload.land_area_sqm, "land_area_sqm")

    prop_code = f"PRP-{project.country_iso}-{secrets.token_hex(4).upper()}"
    prop = Property(
        project_id=project.id,
        property_code=prop_code,
        title=payload.title.strip(),
        country_iso=project.country_iso,
        state_code=payload.state_code.upper(),
        city_or_locality=payload.city_or_locality.strip(),
        address_or_plot_description=payload.address_or_plot_description.strip(),
        land_area_sqm=area_dec,
        claimed_title_type=payload.claimed_title_type.strip(),
        seller_or_vendor_name=payload.seller_or_vendor_name,
        asking_price_amount=asking_dec,
        currency_code=currency,
    )
    session.add(prop)
    await session.flush()

    await record_audit_event(
        session,
        action="properties.registered",
        resource_type="property",
        resource_id=str(prop.id),
        actor_user_id=principal.user.id,
        new_values={"property_code": prop_code, "claimed_title_type": prop.claimed_title_type},
        request=request,
    )
    await session.commit()
    return _serialize_property(await _reload_property(session, prop.id))


@router.get(
    "/projects/{project_id}/properties",
    response_model=list[PropertyDetailDto],
    summary="List properties and 4-tier due diligence progress on a project",
)
async def list_project_properties(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[PropertyDetailDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    props = (
        await session.scalars(
            select(Property)
            .where(Property.project_id == project_id)
            .options(
                selectinload(Property.property_documents),
                selectinload(Property.verifications),
            )
            .order_by(Property.created_at.desc())
        )
    ).all()
    return [_serialize_property(p) for p in props]


@router.post(
    "/properties/{property_id}/documents",
    response_model=PropertyDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Link a private vault document to a property (Tier 1: document_uploaded)",
)
async def attach_document_to_property(
    property_id: uuid.UUID,
    payload: AttachPropertyDocumentPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PropertyDetailDto:
    prop = await _reload_property(session, property_id)
    await verify_project_read_access(session, project_id=prop.project_id, principal=principal)

    try:
        doc_uuid = uuid.UUID(payload.document_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_DOCUMENT_ID",
            message="document_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    doc = await session.scalar(
        select(Document).where(Document.id == doc_uuid, Document.deleted_at.is_(None))
    )
    if doc is None:
        raise DPHAppException(
            code="DOCUMENT_NOT_FOUND",
            message="Vault document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    session.add(
        PropertyDocument(
            property_id=prop.id,
            document_id=doc.id,
            document_role=payload.document_role,
            # Uploading/attaching a document NEVER implies completed verification
            evidence_stage=EvidenceStage.DOCUMENT_UPLOADED.value,
            notes=payload.notes.strip(),
        )
    )
    await record_audit_event(
        session,
        action="properties.document_attached",
        resource_type="property",
        resource_id=str(prop.id),
        actor_user_id=principal.user.id,
        new_values={
            "document_id": str(doc.id),
            "evidence_stage": EvidenceStage.DOCUMENT_UPLOADED.value,
        },
        request=request,
    )
    await session.commit()
    return _serialize_property(await _reload_property(session, prop.id))


@router.post(
    "/properties/{property_id}/verifications",
    response_model=PropertyVerificationDto,
    status_code=status.HTTP_201_CREATED,
    summary="Assign a Verified Property Lawyer, Land Surveyor, or Inspector (Tier 2: check_requested)",
)
async def request_property_due_diligence_check(
    property_id: uuid.UUID,
    payload: RequestPropertyVerificationPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PropertyVerificationDto:
    prop = await _reload_property(session, property_id)
    project = await load_project_with_relations(session, prop.project_id)
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="DUE_DILIGENCE_ASSIGNMENT_FORBIDDEN",
            message="Only the owning Investor or Operations team may commission due diligence checks.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    try:
        specialist_uuid = uuid.UUID(payload.assigned_specialist_user_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_SPECIALIST_ID",
            message="assigned_specialist_user_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    await require_verified_professional(session, user_id=specialist_uuid)

    required_role = VERIFICATION_TYPE_REQUIRED_ROLE[payload.verification_type]
    specialist_roles = set(
        (
            await session.scalars(
                select(Role.slug)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == specialist_uuid)
            )
        ).all()
    )
    if required_role not in specialist_roles:
        raise DPHAppException(
            code="QUALIFIED_DISCIPLINE_REQUIRED",
            message=(
                f"Check '{payload.verification_type}' requires a verified '{required_role}' "
                f"(e.g. NBA Property Lawyer for legal/title reviews, SURCON Land Surveyor for charting)."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"required_role": required_role},
        )

    ver = PropertyVerification(
        property_id=prop.id,
        verification_type=payload.verification_type,
        assigned_specialist_user_id=specialist_uuid,
        assigned_specialist_role=required_role,
        assigned_by_user_id=principal.user.id,
        evidence_stage=EvidenceStage.CHECK_REQUESTED.value,
        finding_outcome="pending",
        risk_classification=RiskClassification.UNASSESSED.value,
    )
    session.add(ver)
    prop.acquisition_status = PropertyAcquisitionStatus.DUE_DILIGENCE_IN_PROGRESS.value
    await session.flush()

    await record_audit_event(
        session,
        action="properties.verification_requested",
        resource_type="property_verification",
        resource_id=str(ver.id),
        actor_user_id=principal.user.id,
        new_values={
            "property_id": str(prop.id),
            "verification_type": ver.verification_type,
            "evidence_stage": ver.evidence_stage,
        },
        request=request,
    )
    await session.commit()

    return PropertyVerificationDto(
        verification_id=str(ver.id),
        property_id=str(ver.property_id),
        verification_type=ver.verification_type,
        assigned_specialist_user_id=str(ver.assigned_specialist_user_id),
        assigned_specialist_role=ver.assigned_specialist_role,
        evidence_stage=ver.evidence_stage,
        finding_outcome=ver.finding_outcome,
        risk_classification=ver.risk_classification,
        registry_or_charting_reference=None,
        findings_summary=None,
        legal_or_technical_opinion=None,
        evidence_document_ids=[],
        completed_at=None,
        confirmed_at=None,
        confirmation_notes=None,
    )


@router.patch(
    "/property-verifications/{verification_id}/report",
    response_model=PropertyVerificationDto,
    summary="Assigned Specialist submits due diligence report & risk classification (Tier 3: check_completed)",
)
async def submit_property_verification_report(
    verification_id: uuid.UUID,
    payload: SubmitPropertyVerificationReportPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PropertyVerificationDto:
    ver = await session.scalar(
        select(PropertyVerification).where(PropertyVerification.id == verification_id)
    )
    if ver is None:
        raise DPHAppException(
            code="PROPERTY_VERIFICATION_NOT_FOUND",
            message="Property verification assignment not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if ver.assigned_specialist_user_id != principal.user.id:
        raise DPHAppException(
            code="NOT_ASSIGNED_DUE_DILIGENCE_SPECIALIST",
            message="Only the assigned qualified specialist may submit this due diligence report.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    await require_verified_professional(session, user_id=principal.user.id)

    now = datetime.now(timezone.utc)
    ver.evidence_stage = EvidenceStage.CHECK_COMPLETED.value
    ver.finding_outcome = payload.finding_outcome
    ver.risk_classification = payload.risk_classification
    ver.registry_or_charting_reference = payload.registry_or_charting_reference
    ver.findings_summary = payload.findings_summary.strip()
    ver.legal_or_technical_opinion = payload.legal_or_technical_opinion
    ver.evidence_document_ids = payload.evidence_document_ids
    ver.completed_at = now

    prop = await _reload_property(session, ver.property_id)
    all_risks = [v.risk_classification for v in prop.verifications] + [payload.risk_classification]
    highest_risk = max(all_risks, key=lambda r: RISK_SEVERITY_ORDER.get(r, 0))
    prop.overall_risk_classification = highest_risk

    if all(
        v.evidence_stage in {EvidenceStage.CHECK_COMPLETED.value, EvidenceStage.INDEPENDENTLY_CONFIRMED.value}
        for v in prop.verifications
    ):
        prop.acquisition_status = PropertyAcquisitionStatus.DUE_DILIGENCE_COMPLETED.value

    await record_audit_event(
        session,
        action="properties.verification_report_submitted",
        resource_type="property_verification",
        resource_id=str(ver.id),
        actor_user_id=principal.user.id,
        new_values={
            "evidence_stage": ver.evidence_stage,
            "finding_outcome": ver.finding_outcome,
            "risk_classification": ver.risk_classification,
        },
        request=request,
    )
    await session.commit()

    return PropertyVerificationDto(
        verification_id=str(ver.id),
        property_id=str(ver.property_id),
        verification_type=ver.verification_type,
        assigned_specialist_user_id=str(ver.assigned_specialist_user_id),
        assigned_specialist_role=ver.assigned_specialist_role,
        evidence_stage=ver.evidence_stage,
        finding_outcome=ver.finding_outcome,
        risk_classification=ver.risk_classification,
        registry_or_charting_reference=ver.registry_or_charting_reference,
        findings_summary=ver.findings_summary,
        legal_or_technical_opinion=ver.legal_or_technical_opinion,
        evidence_document_ids=ver.evidence_document_ids,
        completed_at=now.isoformat(),
        confirmed_at=ver.confirmed_at.isoformat() if ver.confirmed_at else None,
        confirmation_notes=ver.confirmation_notes,
    )


@router.post(
    "/admin/property-verifications/{verification_id}/confirm",
    response_model=PropertyVerificationDto,
    summary="Verification/Compliance Officer independently confirms a completed property check (Tier 4: independently_confirmed)",
)
async def officer_confirm_property_verification(
    verification_id: uuid.UUID,
    payload: OfficerConfirmPropertyCheckPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_verification_reviewer),
    session: AsyncSession = Depends(get_db_session),
) -> PropertyVerificationDto:
    ver = await session.scalar(
        select(PropertyVerification).where(PropertyVerification.id == verification_id)
    )
    if ver is None:
        raise DPHAppException(
            code="PROPERTY_VERIFICATION_NOT_FOUND",
            message="Property verification record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if ver.evidence_stage != EvidenceStage.CHECK_COMPLETED.value:
        raise DPHAppException(
            code="CHECK_NOT_YET_COMPLETED",
            message="Only a completed specialist report ('check_completed') can be independently confirmed.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if ver.assigned_specialist_user_id == principal.user.id:
        raise DPHAppException(
            code="SELF_CONFIRMATION_PROHIBITED",
            message="Independent confirmation must be performed by an officer distinct from the authoring specialist.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(timezone.utc)
    ver.evidence_stage = EvidenceStage.INDEPENDENTLY_CONFIRMED.value
    ver.confirmed_by_officer_user_id = principal.user.id
    ver.confirmed_at = now
    ver.confirmation_notes = payload.confirmation_notes.strip()

    await record_audit_event(
        session,
        action="properties.verification_independently_confirmed",
        resource_type="property_verification",
        resource_id=str(ver.id),
        actor_user_id=principal.user.id,
        new_values={"evidence_stage": ver.evidence_stage},
        request=request,
    )
    await session.commit()

    return PropertyVerificationDto(
        verification_id=str(ver.id),
        property_id=str(ver.property_id),
        verification_type=ver.verification_type,
        assigned_specialist_user_id=str(ver.assigned_specialist_user_id),
        assigned_specialist_role=ver.assigned_specialist_role,
        evidence_stage=ver.evidence_stage,
        finding_outcome=ver.finding_outcome,
        risk_classification=ver.risk_classification,
        registry_or_charting_reference=ver.registry_or_charting_reference,
        findings_summary=ver.findings_summary,
        legal_or_technical_opinion=ver.legal_or_technical_opinion,
        evidence_document_ids=ver.evidence_document_ids,
        completed_at=ver.completed_at.isoformat() if ver.completed_at else None,
        confirmed_at=now.isoformat(),
        confirmation_notes=ver.confirmation_notes,
    )


@router.post(
    "/properties/{property_id}/investor-decision",
    response_model=PropertyDetailDto,
    summary="Owning Investor approves or rejects property acquisition based on due diligence evidence",
)
async def record_investor_property_decision(
    property_id: uuid.UUID,
    payload: InvestorPropertyDecisionPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PropertyDetailDto:
    prop = await _reload_property(session, property_id)
    await verify_project_owning_investor(
        session, project_id=prop.project_id, principal=principal
    )

    prop.acquisition_status = payload.decision
    prop.investor_decision_notes = payload.decision_notes.strip()
    prop.investor_decided_at = datetime.now(timezone.utc)

    await record_audit_event(
        session,
        action="properties.investor_decision",
        resource_type="property",
        resource_id=str(prop.id),
        actor_user_id=principal.user.id,
        new_values={
            "acquisition_status": prop.acquisition_status,
            "overall_risk_classification": prop.overall_risk_classification,
        },
        request=request,
    )
    await session.commit()
    return _serialize_property(prop)
