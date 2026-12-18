"""Independent Inspections, Hard Conflict-of-Interest Engine, Consented GPS Metadata,
Structured Defect Findings, and Reinspection Loop API (Section 10).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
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
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.models.execution import (
    DefectSeverity,
    Inspection,
    InspectionFinding,
    InspectionOutcome,
    MilestoneStatus,
    ProjectMilestone,
)
from app.models.foundation import Role
from app.models.identity import UserRole
from app.models.projects import ProjectLifecycleStatus
from app.modules.projects.access import (
    ADMIN_SLUGS,
    append_project_transition,
    load_project_with_relations,
    require_verified_professional,
    verify_project_read_access,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Independent Inspections & Defect Management"])

EXECUTION_CONFLICT_ROLES = frozenset(
    {
        SystemRole.CONTRACTOR.value,
        SystemRole.PROJECT_MANAGER.value,
        SystemRole.ARCHITECT.value,
        SystemRole.ENGINEER.value,
        SystemRole.QUANTITY_SURVEYOR.value,
    }
)


class ScheduleMilestoneInspectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inspector_user_id: str
    scheduled_for: datetime
    recorded_location_text: str = Field(min_length=4, max_length=255)


class ScheduleReinspectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inspector_user_id: str | None = None
    scheduled_for: datetime


class InspectionFindingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_category: str = Field(min_length=2, max_length=120)
    severity: Literal[
        "observation",
        "minor_defect",
        "major_defect",
        "critical_safety_defect",
    ]
    defect_description: str = Field(min_length=5, max_length=2000)
    corrective_action_required: str | None = Field(default=None, max_length=2000)
    is_resolved: bool = False
    evidence_document_ids: list[str] = Field(default_factory=list)


class SubmitInspectionReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_outcome: Literal[
        "approved",
        "rejected_corrections_required",
        "reinspection_required",
    ]
    executive_summary: str = Field(min_length=15, max_length=4000)
    recommendations: str = Field(default="", max_length=3000)
    gps_consented: bool = False
    gps_latitude: str | None = None
    gps_longitude: str | None = None
    media_and_report_document_ids: list[str] = Field(default_factory=list)
    findings: list[InspectionFindingInput] = Field(default_factory=list)


class InspectionFindingDto(BaseModel):
    finding_id: str
    item_category: str
    severity: str
    defect_description: str
    corrective_action_required: str | None
    is_resolved: bool
    evidence_document_ids: list[str]


class InspectionDetailDto(BaseModel):
    inspection_id: str
    project_id: str
    milestone_id: str | None
    parent_inspection_id: str | None
    inspection_round: int
    inspector_user_id: str
    scheduled_for: str
    conducted_at: str | None
    recorded_location_text: str
    gps_consented: bool
    gps_latitude: str | None
    gps_longitude: str | None
    overall_outcome: str
    executive_summary: str | None
    recommendations: str | None
    media_and_report_document_ids: list[str]
    findings: list[InspectionFindingDto]


def _serialize_inspection(insp: Inspection) -> InspectionDetailDto:
    return InspectionDetailDto(
        inspection_id=str(insp.id),
        project_id=str(insp.project_id),
        milestone_id=str(insp.milestone_id) if insp.milestone_id else None,
        parent_inspection_id=str(insp.parent_inspection_id) if insp.parent_inspection_id else None,
        inspection_round=insp.inspection_round,
        inspector_user_id=str(insp.inspector_user_id),
        scheduled_for=insp.scheduled_for.isoformat(),
        conducted_at=insp.conducted_at.isoformat() if insp.conducted_at else None,
        recorded_location_text=insp.recorded_location_text,
        gps_consented=insp.gps_consented,
        gps_latitude=f"{Decimal(insp.gps_latitude):.6f}" if insp.gps_latitude is not None else None,
        gps_longitude=(
            f"{Decimal(insp.gps_longitude):.6f}" if insp.gps_longitude is not None else None
        ),
        overall_outcome=insp.overall_outcome,
        executive_summary=insp.executive_summary,
        recommendations=insp.recommendations,
        media_and_report_document_ids=insp.media_and_report_document_ids,
        findings=[
            InspectionFindingDto(
                finding_id=str(f.id),
                item_category=f.item_category,
                severity=f.severity,
                defect_description=f.defect_description,
                corrective_action_required=f.corrective_action_required,
                is_resolved=f.is_resolved,
                evidence_document_ids=f.evidence_document_ids,
            )
            for f in insp.findings
        ],
    )


async def _enforce_independent_inspector_coi_guard(
    session: AsyncSession,
    *,
    inspector_uuid: uuid.UUID,
    milestone: ProjectMilestone,
    actor_user_id: uuid.UUID,
    request: Request,
) -> None:
    """Enforce Section 10 hard rule: work-performing professionals cannot verify their own work."""
    await require_verified_professional(session, user_id=inspector_uuid)

    inspector_roles = set(
        (
            await session.scalars(
                select(Role.slug)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == inspector_uuid)
            )
        ).all()
    )
    if SystemRole.INDEPENDENT_INSPECTOR.value not in inspector_roles:
        raise DPHAppException(
            code="INDEPENDENT_INSPECTOR_ROLE_REQUIRED",
            message="Assigned user does not hold the verified 'independent_inspector' role.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    project = await load_project_with_relations(session, milestone.project_id)
    conflict_reason: str | None = None

    if inspector_uuid == project.investor_user_id:
        conflict_reason = "Project owner cannot act as Independent Inspector."
    elif milestone.last_submitted_by_user_id == inspector_uuid or any(
        sub.submitted_by_user_id == inspector_uuid for sub in milestone.submissions
    ):
        conflict_reason = (
            "The professional who submitted milestone work cannot inspect or verify their own work."
        )
    elif any(
        m.user_id == inspector_uuid and m.assigned_role in EXECUTION_CONFLICT_ROLES
        for m in project.members
    ):
        conflict_reason = (
            "Inspector holds an execution/contractor/PM role on this project; independent "
            "verification requires an unconflicted third-party inspector."
        )

    if conflict_reason:
        await record_audit_event(
            session,
            action="inspections.conflict_of_interest_blocked",
            resource_type="project_milestone",
            resource_id=str(milestone.id),
            actor_user_id=actor_user_id,
            new_values={
                "attempted_inspector_user_id": str(inspector_uuid),
                "conflict_reason": conflict_reason,
            },
            request=request,
        )
        await session.commit()
        raise DPHAppException(
            code="CONFLICT_OF_INTEREST_DETECTED",
            message=conflict_reason,
            status_code=status.HTTP_409_CONFLICT,
        )


@router.post(
    "/milestones/{milestone_id}/inspections",
    response_model=InspectionDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Assign a conflict-free Verified Independent Inspector to a submitted milestone",
)
async def schedule_milestone_inspection(
    milestone_id: uuid.UUID,
    payload: ScheduleMilestoneInspectionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InspectionDetailDto:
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

    project = await load_project_with_relations(session, ms.project_id)
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="INSPECTION_ASSIGNMENT_FORBIDDEN",
            message="Only the owning Investor or Operations team may assign an Independent Inspector.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    try:
        inspector_uuid = uuid.UUID(payload.inspector_user_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_INSPECTOR_ID",
            message="inspector_user_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    await _enforce_independent_inspector_coi_guard(
        session,
        inspector_uuid=inspector_uuid,
        milestone=ms,
        actor_user_id=principal.user.id,
        request=request,
    )

    insp = Inspection(
        project_id=project.id,
        milestone_id=ms.id,
        inspection_round=1,
        inspector_user_id=inspector_uuid,
        assigned_by_user_id=principal.user.id,
        scheduled_for=payload.scheduled_for,
        recorded_location_text=payload.recorded_location_text.strip(),
        overall_outcome=InspectionOutcome.SCHEDULED.value,
    )
    session.add(insp)
    ms.status = MilestoneStatus.INSPECTION_SCHEDULED.value
    await session.flush()

    await record_audit_event(
        session,
        action="inspections.scheduled",
        resource_type="inspection",
        resource_id=str(insp.id),
        actor_user_id=principal.user.id,
        new_values={
            "milestone_id": str(ms.id),
            "inspector_user_id": str(inspector_uuid),
            "inspection_round": 1,
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(Inspection)
        .where(Inspection.id == insp.id)
        .options(selectinload(Inspection.findings))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_inspection(reloaded)


@router.post(
    "/inspections/{inspection_id}/report",
    response_model=InspectionDetailDto,
    summary="Assigned Independent Inspector submits geo-tagged findings, defects, and pass/fail decision",
)
async def submit_independent_inspection_report(
    inspection_id: uuid.UUID,
    payload: SubmitInspectionReportRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InspectionDetailDto:
    insp = await session.scalar(
        select(Inspection)
        .where(Inspection.id == inspection_id)
        .options(selectinload(Inspection.findings))
    )
    if insp is None:
        raise DPHAppException(
            code="INSPECTION_NOT_FOUND",
            message="Inspection record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if insp.inspector_user_id != principal.user.id:
        raise DPHAppException(
            code="NOT_ASSIGNED_INSPECTOR",
            message="Only the assigned Independent Inspector may submit this inspection report.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    await require_verified_professional(session, user_id=principal.user.id)

    has_unresolved_blocking_defect = any(
        not f.is_resolved
        and f.severity in {DefectSeverity.MAJOR_DEFECT.value, DefectSeverity.CRITICAL_SAFETY_DEFECT.value}
        for f in payload.findings
    )
    if payload.overall_outcome == InspectionOutcome.APPROVED.value and has_unresolved_blocking_defect:
        raise DPHAppException(
            code="UNRESOLVED_MAJOR_DEFECTS_PREVENT_APPROVAL",
            message="Inspection cannot be marked 'approved' while unresolved major or critical defects exist.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    lat_dec: Decimal | None = None
    lng_dec: Decimal | None = None
    if payload.gps_consented and payload.gps_latitude and payload.gps_longitude:
        try:
            lat_dec = Decimal(payload.gps_latitude)
            lng_dec = Decimal(payload.gps_longitude)
        except InvalidOperation as exc:
            raise DPHAppException(
                code="INVALID_GPS_COORDINATES",
                message="GPS latitude and longitude must be valid decimal coordinates.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

    now = datetime.now(timezone.utc)
    insp.conducted_at = now
    insp.gps_consented = payload.gps_consented
    # NDPA 2023 privacy rule: never persist GPS coordinates without explicit consent
    insp.gps_latitude = lat_dec if payload.gps_consented else None
    insp.gps_longitude = lng_dec if payload.gps_consented else None
    insp.overall_outcome = payload.overall_outcome
    insp.executive_summary = payload.executive_summary.strip()
    insp.recommendations = payload.recommendations.strip()
    insp.media_and_report_document_ids = payload.media_and_report_document_ids

    insp.findings.clear()
    await session.flush()
    for f in payload.findings:
        session.add(
            InspectionFinding(
                inspection_id=insp.id,
                item_category=f.item_category.strip(),
                severity=f.severity,
                defect_description=f.defect_description.strip(),
                corrective_action_required=f.corrective_action_required,
                is_resolved=f.is_resolved,
                evidence_document_ids=f.evidence_document_ids,
            )
        )

    if insp.milestone_id:
        ms = await session.scalar(
            select(ProjectMilestone).where(ProjectMilestone.id == insp.milestone_id)
        )
        project = await load_project_with_relations(session, insp.project_id)
        if ms is not None:
            if payload.overall_outcome == InspectionOutcome.APPROVED.value:
                ms.status = MilestoneStatus.INSPECTION_APPROVED.value
                ms.inspection_approved_at = now
                append_project_transition(
                    session,
                    project=project,
                    to_status=ProjectLifecycleStatus.AWAITING_MILESTONE_APPROVAL.value,
                    actor_user_id=principal.user.id,
                    notes=(
                        f"Independent inspection (round {insp.inspection_round}) approved "
                        f"Milestone #{ms.sequence_number}; awaiting Investor review."
                    ),
                )
            else:
                ms.status = MilestoneStatus.INSPECTED_DEFECTS_NOTED.value

    await record_audit_event(
        session,
        action="inspections.report_submitted",
        resource_type="inspection",
        resource_id=str(insp.id),
        actor_user_id=principal.user.id,
        new_values={
            "overall_outcome": insp.overall_outcome,
            "findings_count": len(payload.findings),
            "inspection_round": insp.inspection_round,
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(Inspection)
        .where(Inspection.id == insp.id)
        .options(selectinload(Inspection.findings))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_inspection(reloaded)


@router.post(
    "/inspections/{inspection_id}/reinspections",
    response_model=InspectionDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule a versioned Reinspection round after defect corrections",
)
async def schedule_reinspection_round(
    inspection_id: uuid.UUID,
    payload: ScheduleReinspectionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InspectionDetailDto:
    prior = await session.scalar(select(Inspection).where(Inspection.id == inspection_id))
    if prior is None:
        raise DPHAppException(
            code="INSPECTION_NOT_FOUND",
            message="Prior inspection not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    project = await load_project_with_relations(session, prior.project_id)
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="REINSPECTION_FORBIDDEN",
            message="Only the owning Investor or Operations team may schedule a reinspection.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    inspector_uuid = (
        uuid.UUID(payload.inspector_user_id)
        if payload.inspector_user_id
        else prior.inspector_user_id
    )

    if prior.milestone_id:
        ms = await session.scalar(
            select(ProjectMilestone)
            .where(ProjectMilestone.id == prior.milestone_id)
            .options(selectinload(ProjectMilestone.submissions))
        )
        if ms is not None:
            await _enforce_independent_inspector_coi_guard(
                session,
                inspector_uuid=inspector_uuid,
                milestone=ms,
                actor_user_id=principal.user.id,
                request=request,
            )
            ms.status = MilestoneStatus.INSPECTION_SCHEDULED.value

    next_round = prior.inspection_round + 1
    reinsp = Inspection(
        project_id=prior.project_id,
        milestone_id=prior.milestone_id,
        property_id=prior.property_id,
        parent_inspection_id=prior.id,
        inspection_round=next_round,
        inspector_user_id=inspector_uuid,
        assigned_by_user_id=principal.user.id,
        scheduled_for=payload.scheduled_for,
        recorded_location_text=prior.recorded_location_text,
        overall_outcome=InspectionOutcome.SCHEDULED.value,
    )
    session.add(reinsp)
    await session.flush()

    await record_audit_event(
        session,
        action="inspections.reinspection_scheduled",
        resource_type="inspection",
        resource_id=str(reinsp.id),
        actor_user_id=principal.user.id,
        new_values={
            "parent_inspection_id": str(prior.id),
            "inspection_round": next_round,
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(Inspection)
        .where(Inspection.id == reinsp.id)
        .options(selectinload(Inspection.findings))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_inspection(reloaded)


@router.get(
    "/projects/{project_id}/inspections",
    response_model=list[InspectionDetailDto],
    summary="List full versioned inspection & defect history on a project",
)
async def list_project_inspections(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[InspectionDetailDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(Inspection)
            .where(Inspection.project_id == project_id)
            .options(selectinload(Inspection.findings))
            .order_by(Inspection.created_at.desc())
        )
    ).all()
    return [_serialize_inspection(i) for i in items]
