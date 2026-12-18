"""MVP 2: Construction Bills of Quantities (BOQ), Progress Updates, Milestones,
Work Submissions, and Investor Milestone Approval Gate API.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.models.execution import (
    BillOfQuantities,
    MilestoneStatus,
    MilestoneSubmission,
    ProjectMilestone,
    ProjectProgressUpdate,
)
from app.models.projects import AssignmentStatus, ProjectLifecycleStatus
from app.modules.projects.access import (
    ADMIN_SLUGS,
    MONEY_QUANT,
    append_project_transition,
    format_decimal_4,
    parse_positive_decimal_money,
    require_verified_professional,
    verify_project_owning_investor,
    verify_project_read_access,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["MVP 2 — Construction BOQs, Progress & Milestones"])


class BoqItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_code: str = Field(min_length=1, max_length=32)
    description: str = Field(min_length=3, max_length=255)
    material_specification: str = Field(default="", max_length=255)
    unit: str = Field(min_length=1, max_length=24)
    quantity: str
    unit_rate: str


class BoqSectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_name: str = Field(min_length=2, max_length=120)
    items: list[BoqItemInput] = Field(min_length=1)


class CreateBoqRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str | None = None
    title: str = Field(min_length=4, max_length=180)
    currency_code: str = Field(min_length=3, max_length=3)
    contingency_amount: str = Field(default="0.0000")
    tax_amount: str = Field(default="0.0000")
    sections: list[BoqSectionInput] = Field(min_length=1)


class BoqResponseDto(BaseModel):
    boq_id: str
    project_id: str
    reference_number: str
    title: str
    version_number: int
    currency_code: str
    sections_and_items: list[dict[str, Any]]
    subtotal_amount: str
    contingency_amount: str
    tax_amount: str
    total_amount: str
    status: str
    approved_at: str | None


class CreateMilestoneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sequence_number: int = Field(ge=1, le=200)
    title: str = Field(min_length=4, max_length=180)
    description: str = Field(min_length=10, max_length=3000)
    scheduled_due_date: date | None = None
    allocated_amount: str = Field(description="Exact decimal string in project currency")
    requires_independent_inspection: bool = True


class SubmitMilestoneWorkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    completion_notes: str = Field(min_length=10, max_length=4000)
    evidence_document_ids: list[str] = Field(default_factory=list)


class InvestorApproveMilestoneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_notes: str = Field(min_length=5, max_length=2000)


class MilestoneSubmissionDto(BaseModel):
    submission_number: int
    submitted_by_user_id: str
    completion_notes: str
    evidence_document_ids: list[str]
    created_at: str


class MilestoneDetailDto(BaseModel):
    milestone_id: str
    project_id: str
    sequence_number: int
    title: str
    description: str
    scheduled_due_date: str | None
    allocated_amount: str
    currency_code: str
    requires_independent_inspection: bool
    status: str
    last_submitted_by_user_id: str | None
    inspection_approved_at: str | None
    investor_approved_at: str | None
    investor_approval_notes: str | None
    submissions: list[MilestoneSubmissionDto]


class CreateProgressUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    milestone_id: str | None = None
    headline: str = Field(min_length=4, max_length=180)
    progress_percentage: int = Field(ge=0, le=100)
    narrative_report: str = Field(min_length=10, max_length=5000)
    media_document_ids: list[str] = Field(default_factory=list)


class ProgressUpdateDto(BaseModel):
    update_id: str
    project_id: str
    milestone_id: str | None
    author_user_id: str
    headline: str
    progress_percentage: int
    narrative_report: str
    media_document_ids: list[str]
    created_at: str


def _serialize_boq(boq: BillOfQuantities) -> BoqResponseDto:
    return BoqResponseDto(
        boq_id=str(boq.id),
        project_id=str(boq.project_id),
        reference_number=boq.reference_number,
        title=boq.title,
        version_number=boq.version_number,
        currency_code=boq.currency_code,
        sections_and_items=boq.sections_and_items,
        subtotal_amount=format_decimal_4(boq.subtotal_amount),
        contingency_amount=format_decimal_4(boq.contingency_amount),
        tax_amount=format_decimal_4(boq.tax_amount),
        total_amount=format_decimal_4(boq.total_amount),
        status=boq.status,
        approved_at=boq.approved_at.isoformat() if boq.approved_at else None,
    )


def _serialize_milestone(ms: ProjectMilestone) -> MilestoneDetailDto:
    return MilestoneDetailDto(
        milestone_id=str(ms.id),
        project_id=str(ms.project_id),
        sequence_number=ms.sequence_number,
        title=ms.title,
        description=ms.description,
        scheduled_due_date=ms.scheduled_due_date.isoformat() if ms.scheduled_due_date else None,
        allocated_amount=format_decimal_4(ms.allocated_amount),
        currency_code=ms.currency_code,
        requires_independent_inspection=ms.requires_independent_inspection,
        status=ms.status,
        last_submitted_by_user_id=(
            str(ms.last_submitted_by_user_id) if ms.last_submitted_by_user_id else None
        ),
        inspection_approved_at=(
            ms.inspection_approved_at.isoformat() if ms.inspection_approved_at else None
        ),
        investor_approved_at=(
            ms.investor_approved_at.isoformat() if ms.investor_approved_at else None
        ),
        investor_approval_notes=ms.investor_approval_notes,
        submissions=[
            MilestoneSubmissionDto(
                submission_number=s.submission_number,
                submitted_by_user_id=str(s.submitted_by_user_id),
                completion_notes=s.completion_notes,
                evidence_document_ids=s.evidence_document_ids,
                created_at=s.created_at.isoformat(),
            )
            for s in ms.submissions
        ],
    )


@router.post(
    "/projects/{project_id}/boqs",
    response_model=BoqResponseDto,
    status_code=status.HTTP_201_CREATED,
    summary="Verified Specialist submits a multi-section Decimal Bill of Quantities (BOQ)",
)
async def create_bill_of_quantities(
    project_id: uuid.UUID,
    payload: CreateBoqRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> BoqResponseDto:
    await require_verified_professional(session, user_id=principal.user.id)
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )

    currency = payload.currency_code.upper()
    if currency != project.currency_code:
        raise DPHAppException(
            code="CURRENCY_MISMATCH",
            message=f"BOQ currency ({currency}) must match project currency ({project.currency_code}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    subtotal = Decimal("0.0000")
    normalized_sections: list[dict[str, Any]] = []

    for sec in payload.sections:
        sec_subtotal = Decimal("0.0000")
        sec_items: list[dict[str, str]] = []
        for it in sec.items:
            qty = parse_positive_decimal_money(it.quantity, f"boq.{it.item_code}.quantity")
            rate = parse_positive_decimal_money(it.unit_rate, f"boq.{it.item_code}.unit_rate")
            amount = (qty * rate).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
            sec_subtotal += amount
            sec_items.append(
                {
                    "item_code": it.item_code.strip(),
                    "description": it.description.strip(),
                    "material_specification": it.material_specification.strip(),
                    "unit": it.unit.strip(),
                    "quantity": format_decimal_4(qty),
                    "unit_rate": format_decimal_4(rate),
                    "amount": format_decimal_4(amount),
                }
            )
        subtotal += sec_subtotal
        normalized_sections.append(
            {
                "section_name": sec.section_name.strip(),
                "section_subtotal": format_decimal_4(sec_subtotal),
                "items": sec_items,
            }
        )

    contingency_dec = parse_positive_decimal_money(
        payload.contingency_amount, "contingency_amount", allow_zero=True
    )
    tax_dec = parse_positive_decimal_money(payload.tax_amount, "tax_amount", allow_zero=True)
    total_dec = (subtotal + contingency_dec + tax_dec).quantize(MONEY_QUANT)

    prop_uuid = uuid.UUID(payload.proposal_id) if payload.proposal_id else None
    boq_ref = f"BOQ-{project.country_iso}-{secrets.token_hex(4).upper()}"

    boq = BillOfQuantities(
        project_id=project.id,
        proposal_id=prop_uuid,
        prepared_by_user_id=principal.user.id,
        reference_number=boq_ref,
        title=payload.title.strip(),
        version_number=1,
        currency_code=currency,
        sections_and_items=normalized_sections,
        subtotal_amount=subtotal,
        contingency_amount=contingency_dec,
        tax_amount=tax_dec,
        total_amount=total_dec,
        status="submitted",
    )
    session.add(boq)
    await session.flush()

    await record_audit_event(
        session,
        action="boqs.submitted",
        resource_type="bill_of_quantities",
        resource_id=str(boq.id),
        actor_user_id=principal.user.id,
        new_values={"reference_number": boq_ref, "total_amount": format_decimal_4(total_dec)},
        request=request,
    )
    await session.commit()
    return _serialize_boq(boq)


@router.get(
    "/projects/{project_id}/boqs",
    response_model=list[BoqResponseDto],
    summary="List Bills of Quantities prepared for a project",
)
async def list_project_boqs(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[BoqResponseDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(BillOfQuantities)
            .where(BillOfQuantities.project_id == project_id)
            .order_by(BillOfQuantities.created_at.desc())
        )
    ).all()
    return [_serialize_boq(b) for b in items]


@router.post(
    "/boqs/{boq_id}/approve",
    response_model=BoqResponseDto,
    summary="Owning Investor approves a Bill of Quantities",
)
async def investor_approve_boq(
    boq_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> BoqResponseDto:
    boq = await session.scalar(select(BillOfQuantities).where(BillOfQuantities.id == boq_id))
    if boq is None:
        raise DPHAppException(
            code="BOQ_NOT_FOUND",
            message="Bill of Quantities not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    await verify_project_owning_investor(session, project_id=boq.project_id, principal=principal)

    boq.status = "investor_approved"
    boq.approved_by_user_id = principal.user.id
    boq.approved_at = datetime.now(timezone.utc)

    await record_audit_event(
        session,
        action="boqs.investor_approved",
        resource_type="bill_of_quantities",
        resource_id=str(boq.id),
        actor_user_id=principal.user.id,
        new_values={"status": boq.status},
        request=request,
    )
    await session.commit()
    return _serialize_boq(boq)


@router.post(
    "/projects/{project_id}/milestones",
    response_model=MilestoneDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Define a Project Milestone schedule item",
)
async def create_project_milestone(
    project_id: uuid.UUID,
    payload: CreateMilestoneRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MilestoneDetailDto:
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="MILESTONE_CREATION_FORBIDDEN",
            message="Only the owning Investor or Operations team may define project milestones.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    existing_seq = await session.scalar(
        select(ProjectMilestone.id).where(
            ProjectMilestone.project_id == project.id,
            ProjectMilestone.sequence_number == payload.sequence_number,
        )
    )
    if existing_seq:
        raise DPHAppException(
            code="DUPLICATE_MILESTONE_SEQUENCE",
            message=f"Milestone sequence {payload.sequence_number} already exists on this project.",
            status_code=status.HTTP_409_CONFLICT,
        )

    alloc = parse_positive_decimal_money(payload.allocated_amount, "allocated_amount")
    ms = ProjectMilestone(
        project_id=project.id,
        sequence_number=payload.sequence_number,
        title=payload.title.strip(),
        description=payload.description.strip(),
        scheduled_due_date=payload.scheduled_due_date,
        allocated_amount=alloc,
        currency_code=project.currency_code,
        requires_independent_inspection=payload.requires_independent_inspection,
        status=MilestoneStatus.PLANNED.value,
    )
    session.add(ms)
    await session.flush()

    await record_audit_event(
        session,
        action="milestones.created",
        resource_type="project_milestone",
        resource_id=str(ms.id),
        actor_user_id=principal.user.id,
        new_values={
            "sequence_number": ms.sequence_number,
            "allocated_amount": format_decimal_4(alloc),
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(ProjectMilestone)
        .where(ProjectMilestone.id == ms.id)
        .options(selectinload(ProjectMilestone.submissions))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_milestone(reloaded)


@router.get(
    "/projects/{project_id}/milestones",
    response_model=list[MilestoneDetailDto],
    summary="List milestones and submission histories for a project",
)
async def list_project_milestones(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[MilestoneDetailDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(ProjectMilestone)
            .where(ProjectMilestone.project_id == project_id)
            .options(selectinload(ProjectMilestone.submissions))
            .order_by(ProjectMilestone.sequence_number)
        )
    ).all()
    return [_serialize_milestone(m) for m in items]


@router.post(
    "/milestones/{milestone_id}/submit",
    response_model=MilestoneDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Assigned Execution Specialist submits milestone completion claim (never triggers automatic payout)",
)
async def submit_milestone_work_complete(
    milestone_id: uuid.UUID,
    payload: SubmitMilestoneWorkRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MilestoneDetailDto:
    await require_verified_professional(session, user_id=principal.user.id)

    ms = await session.scalar(
        select(ProjectMilestone)
        .where(ProjectMilestone.id == milestone_id)
        .options(selectinload(ProjectMilestone.submissions))
    )
    if ms is None:
        raise DPHAppException(
            code="MILESTONE_NOT_FOUND",
            message="Milestone not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    project = await verify_project_read_access(
        session, project_id=ms.project_id, principal=principal
    )
    is_execution_member = any(
        m.user_id == principal.user.id
        and not m.is_read_only
        and m.assigned_role != "independent_inspector"
        and m.assignment_status in {AssignmentStatus.INVITED.value, AssignmentStatus.ACCEPTED.value}
        for m in project.members
    )
    if not is_execution_member:
        raise DPHAppException(
            code="EXECUTION_MEMBER_REQUIRED",
            message="Only an assigned non-inspector execution professional on the project may submit milestone completion.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    next_sub = len(ms.submissions) + 1
    session.add(
        MilestoneSubmission(
            milestone_id=ms.id,
            submitted_by_user_id=principal.user.id,
            submission_number=next_sub,
            completion_notes=payload.completion_notes.strip(),
            evidence_document_ids=payload.evidence_document_ids,
        )
    )
    ms.status = MilestoneStatus.WORK_SUBMITTED.value
    ms.last_submitted_by_user_id = principal.user.id

    if ms.requires_independent_inspection:
        append_project_transition(
            session,
            project=project,
            to_status=ProjectLifecycleStatus.INSPECTION_PENDING.value,
            actor_user_id=principal.user.id,
            notes=f"Milestone #{ms.sequence_number} ('{ms.title}') submitted (submission #{next_sub}); independent inspection required.",
        )

    await record_audit_event(
        session,
        action="milestones.work_submitted",
        resource_type="project_milestone",
        resource_id=str(ms.id),
        actor_user_id=principal.user.id,
        new_values={"status": ms.status, "submission_number": next_sub},
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(ProjectMilestone)
        .where(ProjectMilestone.id == ms.id)
        .options(selectinload(ProjectMilestone.submissions))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_milestone(reloaded)


@router.post(
    "/milestones/{milestone_id}/approve",
    response_model=MilestoneDetailDto,
    summary="Owning Investor approves milestone ONLY after required Independent Inspection sign-off",
)
async def investor_approve_milestone(
    milestone_id: uuid.UUID,
    payload: InvestorApproveMilestoneRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MilestoneDetailDto:
    ms = await session.scalar(
        select(ProjectMilestone)
        .where(ProjectMilestone.id == milestone_id)
        .options(selectinload(ProjectMilestone.submissions))
    )
    if ms is None:
        raise DPHAppException(
            code="MILESTONE_NOT_FOUND",
            message="Milestone not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    await verify_project_owning_investor(session, project_id=ms.project_id, principal=principal)

    if ms.requires_independent_inspection and ms.status != MilestoneStatus.INSPECTION_APPROVED.value:
        raise DPHAppException(
            code="INDEPENDENT_INSPECTION_APPROVAL_REQUIRED",
            message=(
                "Milestone cannot be approved by the Investor until an Independent Inspector "
                "has inspected the site and recorded an approved inspection report."
            ),
            status_code=status.HTTP_409_CONFLICT,
            details={"current_milestone_status": ms.status},
        )

    if not ms.requires_independent_inspection and ms.status != MilestoneStatus.WORK_SUBMITTED.value:
        raise DPHAppException(
            code="MILESTONE_WORK_NOT_SUBMITTED",
            message="Milestone work must be submitted before Investor approval.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(timezone.utc)
    ms.status = MilestoneStatus.INVESTOR_APPROVED.value
    ms.investor_approved_at = now
    ms.investor_approval_notes = payload.approval_notes.strip()

    await record_audit_event(
        session,
        action="milestones.investor_approved",
        resource_type="project_milestone",
        resource_id=str(ms.id),
        actor_user_id=principal.user.id,
        new_values={"status": ms.status},
        request=request,
    )
    await session.commit()
    return _serialize_milestone(ms)


@router.post(
    "/projects/{project_id}/progress-updates",
    response_model=ProgressUpdateDto,
    status_code=status.HTTP_201_CREATED,
    summary="Assigned Professional posts a construction progress update with photos/videos",
)
async def create_progress_update(
    project_id: uuid.UUID,
    payload: CreateProgressUpdateRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProgressUpdateDto:
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    ms_uuid = uuid.UUID(payload.milestone_id) if payload.milestone_id else None

    upd = ProjectProgressUpdate(
        project_id=project.id,
        milestone_id=ms_uuid,
        author_user_id=principal.user.id,
        headline=payload.headline.strip(),
        progress_percentage=payload.progress_percentage,
        narrative_report=payload.narrative_report.strip(),
        media_document_ids=payload.media_document_ids,
    )
    session.add(upd)
    await session.flush()

    await record_audit_event(
        session,
        action="projects.progress_update_posted",
        resource_type="project_progress_update",
        resource_id=str(upd.id),
        actor_user_id=principal.user.id,
        new_values={"progress_percentage": upd.progress_percentage},
        request=request,
    )
    await session.commit()

    return ProgressUpdateDto(
        update_id=str(upd.id),
        project_id=str(upd.project_id),
        milestone_id=str(upd.milestone_id) if upd.milestone_id else None,
        author_user_id=str(upd.author_user_id),
        headline=upd.headline,
        progress_percentage=upd.progress_percentage,
        narrative_report=upd.narrative_report,
        media_document_ids=upd.media_document_ids,
        created_at=upd.created_at.isoformat(),
    )


@router.get(
    "/projects/{project_id}/progress-updates",
    response_model=list[ProgressUpdateDto],
    summary="List chronological construction progress updates on a project",
)
async def list_progress_updates(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProgressUpdateDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(ProjectProgressUpdate)
            .where(ProjectProgressUpdate.project_id == project_id)
            .order_by(ProjectProgressUpdate.created_at.desc())
        )
    ).all()
    return [
        ProgressUpdateDto(
            update_id=str(u.id),
            project_id=str(u.project_id),
            milestone_id=str(u.milestone_id) if u.milestone_id else None,
            author_user_id=str(u.author_user_id),
            headline=u.headline,
            progress_percentage=u.progress_percentage,
            narrative_report=u.narrative_report,
            media_document_ids=u.media_document_ids,
            created_at=u.created_at.isoformat(),
        )
        for u in items
    ]
