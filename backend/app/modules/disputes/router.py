"""Structured Dispute Management, Evidence Attachment, Escalation & Resolution API (Section 13)."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_any_role,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.models.communication import (
    Dispute,
    DisputeCategory,
    DisputeEvidence,
    DisputeResolutionOutcome,
    DisputeResponse,
    DisputeSeverity,
    DisputeStatus,
    NotificationCategory,
)
from app.models.execution import Document, MalwareScanStatus, ProjectMilestone
from app.models.finance import PaymentInstruction
from app.models.projects import AssignmentStatus, ProjectLifecycleStatus
from app.modules.projects.access import (
    ADMIN_SLUGS,
    append_project_transition,
    load_project_with_relations,
    verify_project_read_access,
    verify_project_write_access,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import emit_user_notification

router = APIRouter(tags=["Dispute Resolution & Evidence Management"])

DISPUTE_STAFF_ROLES = (
    SystemRole.OPERATIONS_MANAGER,
    SystemRole.CUSTOMER_SUPPORT,
    SystemRole.COMPLIANCE_OFFICER,
    SystemRole.FINANCE_OFFICER,
    SystemRole.ADMINISTRATOR,
    SystemRole.SUPER_ADMINISTRATOR,
)


class OpenDisputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: DisputeCategory
    severity: DisputeSeverity = DisputeSeverity.MEDIUM
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=15, max_length=5000)
    milestone_id: str | None = None
    payment_instruction_id: str | None = None
    subject_professional_user_id: str | None = None
    hold_project_payouts: bool = False
    evidence_document_ids: list[str] = Field(default_factory=list)


class PostDisputeResponseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=3, max_length=4000)


class AttachDisputeEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    evidence_note: str = Field(min_length=3, max_length=1000)


class EscalateDisputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    escalation_reason: str = Field(min_length=10, max_length=3000)
    hold_project_payouts: bool = True


class ResolveDisputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolution_outcome: DisputeResolutionOutcome
    resolution_summary: str = Field(min_length=10, max_length=4000)
    financial_action_note: str | None = Field(default=None, max_length=2000)
    release_payout_hold: bool = True


class DisputeResponseDto(BaseModel):
    response_id: str
    author_user_id: str
    author_role_context: str
    response_type: str
    body: str
    created_at: str


class DisputeEvidenceDto(BaseModel):
    evidence_id: str
    submitted_by_user_id: str
    document_id: str
    evidence_note: str
    created_at: str


class DisputeDto(BaseModel):
    dispute_id: str
    dispute_number: str
    project_id: str
    raised_by_user_id: str
    milestone_id: str | None
    payment_instruction_id: str | None
    subject_professional_user_id: str | None
    category: str
    severity: str
    title: str
    description: str
    status: str
    hold_project_payouts: bool
    escalated_at: str | None
    escalation_reason: str | None
    resolution_outcome: str | None
    resolution_summary: str | None
    financial_action_note: str | None
    resolved_at: str | None
    created_at: str
    responses: list[DisputeResponseDto]
    evidence_items: list[DisputeEvidenceDto]


def _serialize_dispute(d: Dispute) -> DisputeDto:
    return DisputeDto(
        dispute_id=str(d.id),
        dispute_number=d.dispute_number,
        project_id=str(d.project_id),
        raised_by_user_id=str(d.raised_by_user_id),
        milestone_id=str(d.milestone_id) if d.milestone_id else None,
        payment_instruction_id=(
            str(d.payment_instruction_id) if d.payment_instruction_id else None
        ),
        subject_professional_user_id=(
            str(d.subject_professional_user_id) if d.subject_professional_user_id else None
        ),
        category=d.category,
        severity=d.severity,
        title=d.title,
        description=d.description,
        status=d.status,
        hold_project_payouts=d.hold_project_payouts,
        escalated_at=d.escalated_at.isoformat() if d.escalated_at else None,
        escalation_reason=d.escalation_reason,
        resolution_outcome=d.resolution_outcome,
        resolution_summary=d.resolution_summary,
        financial_action_note=d.financial_action_note,
        resolved_at=d.resolved_at.isoformat() if d.resolved_at else None,
        created_at=d.created_at.isoformat(),
        responses=[
            DisputeResponseDto(
                response_id=str(r.id),
                author_user_id=str(r.author_user_id),
                author_role_context=r.author_role_context,
                response_type=r.response_type,
                body=r.body,
                created_at=r.created_at.isoformat(),
            )
            for r in d.responses
        ],
        evidence_items=[
            DisputeEvidenceDto(
                evidence_id=str(e.id),
                submitted_by_user_id=str(e.submitted_by_user_id),
                document_id=str(e.document_id),
                evidence_note=e.evidence_note,
                created_at=e.created_at.isoformat(),
            )
            for e in d.evidence_items
        ],
    )


async def _load_dispute(session: AsyncSession, dispute_id: uuid.UUID) -> Dispute:
    dispute = await session.scalar(
        select(Dispute)
        .where(Dispute.id == dispute_id)
        .options(
            selectinload(Dispute.responses),
            selectinload(Dispute.evidence_items),
        )
        .execution_options(populate_existing=True)
    )
    if dispute is None:
        raise DPHAppException(
            code="DISPUTE_NOT_FOUND",
            message="Dispute not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return dispute


async def _validate_project_document(
    session: AsyncSession, *, project_id: uuid.UUID, raw_doc_id: str
) -> uuid.UUID:
    try:
        doc_uuid = uuid.UUID(raw_doc_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_DOCUMENT_ID",
            message="document_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc
    doc = await session.scalar(
        select(Document)
        .where(Document.id == doc_uuid, Document.project_id == project_id)
        .options(selectinload(Document.versions))
    )
    if doc is None:
        raise DPHAppException(
            code="EVIDENCE_DOCUMENT_NOT_IN_PROJECT",
            message="Dispute evidence document must belong to the same project.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    latest_ver = doc.versions[-1] if doc.versions else None
    if latest_ver is None or latest_ver.malware_scan_status != MalwareScanStatus.CLEAN.value:
        raise DPHAppException(
            code="EVIDENCE_DOCUMENT_QUARANTINED",
            message="Unscanned or quarantined documents cannot be attached as dispute evidence.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return doc.id


@router.post(
    "/projects/{project_id}/disputes",
    response_model=DisputeDto,
    status_code=status.HTTP_201_CREATED,
    summary="Raise a structured project complaint or dispute with optional Vault evidence",
)
async def open_project_dispute(
    project_id: uuid.UUID,
    payload: OpenDisputeRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> DisputeDto:
    project = await verify_project_write_access(
        session, project_id=project_id, principal=principal
    )

    milestone_uuid: uuid.UUID | None = None
    if payload.milestone_id:
        milestone_uuid = uuid.UUID(payload.milestone_id)
        ms = await session.scalar(
            select(ProjectMilestone).where(
                ProjectMilestone.id == milestone_uuid, ProjectMilestone.project_id == project.id
            )
        )
        if ms is None:
            raise DPHAppException(
                code="MILESTONE_NOT_IN_PROJECT",
                message="Referenced milestone does not belong to this project.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    pi_uuid: uuid.UUID | None = None
    if payload.payment_instruction_id:
        pi_uuid = uuid.UUID(payload.payment_instruction_id)
        pi = await session.scalar(
            select(PaymentInstruction).where(
                PaymentInstruction.id == pi_uuid, PaymentInstruction.project_id == project.id
            )
        )
        if pi is None:
            raise DPHAppException(
                code="PAYMENT_INSTRUCTION_NOT_IN_PROJECT",
                message="Referenced payment instruction does not belong to this project.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    subject_pro_uuid = (
        uuid.UUID(payload.subject_professional_user_id)
        if payload.subject_professional_user_id
        else None
    )

    dispute_num = f"DSP-{project.country_iso}-{secrets.token_hex(4).upper()}"
    dispute = Dispute(
        dispute_number=dispute_num,
        project_id=project.id,
        raised_by_user_id=principal.user.id,
        milestone_id=milestone_uuid,
        payment_instruction_id=pi_uuid,
        subject_professional_user_id=subject_pro_uuid,
        category=payload.category.value,
        severity=payload.severity.value,
        title=payload.title.strip(),
        description=payload.description.strip(),
        status=DisputeStatus.OPEN.value,
        hold_project_payouts=payload.hold_project_payouts,
    )
    session.add(dispute)
    await session.flush()

    for raw_doc_id in payload.evidence_document_ids:
        doc_uuid = await _validate_project_document(
            session, project_id=project.id, raw_doc_id=raw_doc_id
        )
        session.add(
            DisputeEvidence(
                dispute_id=dispute.id,
                submitted_by_user_id=principal.user.id,
                document_id=doc_uuid,
                evidence_note="Initial complaint evidence",
            )
        )

    if payload.hold_project_payouts and project.status != ProjectLifecycleStatus.DISPUTED.value:
        append_project_transition(
            session,
            project=project,
            to_status=ProjectLifecycleStatus.DISPUTED.value,
            actor_user_id=principal.user.id,
            notes=f"Dispute {dispute_num} opened with payout hold ({payload.severity.value}).",
        )

    # Notify other project participants
    notify_ids: set[uuid.UUID] = {project.investor_user_id}
    for m in project.members:
        if m.assignment_status in {
            AssignmentStatus.INVITED.value,
            AssignmentStatus.ACCEPTED.value,
        }:
            notify_ids.add(m.user_id)
    notify_ids.discard(principal.user.id)
    for uid in notify_ids:
        await emit_user_notification(
            session,
            user_id=uid,
            project_id=project.id,
            category=NotificationCategory.DISPUTE.value,
            title=f"Dispute {dispute_num} opened",
            body=dispute.title,
            action_url=f"/communications?projectId={project.id}",
        )

    await record_audit_event(
        session,
        action="disputes.opened",
        resource_type="dispute",
        resource_id=str(dispute.id),
        actor_user_id=principal.user.id,
        new_values={
            "dispute_number": dispute_num,
            "category": dispute.category,
            "severity": dispute.severity,
            "hold_project_payouts": dispute.hold_project_payouts,
        },
        request=request,
    )
    await session.commit()
    loaded = await _load_dispute(session, dispute.id)
    return _serialize_dispute(loaded)


@router.get(
    "/projects/{project_id}/disputes",
    response_model=list[DisputeDto],
    summary="List disputes raised on a project (Family Observers have read-only access)",
)
async def list_project_disputes(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[DisputeDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(Dispute)
            .where(Dispute.project_id == project_id)
            .options(selectinload(Dispute.responses), selectinload(Dispute.evidence_items))
            .order_by(Dispute.created_at.desc())
        )
    ).all()
    return [_serialize_dispute(d) for d in items]


@router.get(
    "/disputes/{dispute_id}",
    response_model=DisputeDto,
    summary="Get full dispute dossier, responses, and evidence",
)
async def get_dispute_detail(
    dispute_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> DisputeDto:
    dispute = await _load_dispute(session, dispute_id)
    await verify_project_read_access(session, project_id=dispute.project_id, principal=principal)
    return _serialize_dispute(dispute)


@router.post(
    "/disputes/{dispute_id}/responses",
    response_model=DisputeDto,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a party response or operations review note on a dispute",
)
async def post_dispute_response(
    dispute_id: uuid.UUID,
    payload: PostDisputeResponseRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> DisputeDto:
    dispute = await _load_dispute(session, dispute_id)
    project = await verify_project_write_access(
        session, project_id=dispute.project_id, principal=principal
    )
    if dispute.status in {DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value}:
        raise DPHAppException(
            code="DISPUTE_ALREADY_RESOLVED",
            message="Cannot post responses to a resolved or closed dispute.",
            status_code=status.HTTP_409_CONFLICT,
        )

    is_staff = bool(principal.roles & ADMIN_SLUGS)
    if is_staff:
        role_ctx = "operations_officer"
        resp_type = "officer_review"
        if dispute.status == DisputeStatus.OPEN.value:
            dispute.status = DisputeStatus.UNDER_REVIEW.value
            dispute.assigned_officer_user_id = principal.user.id
    elif project.investor_user_id == principal.user.id:
        role_ctx = "investor"
        resp_type = "party_response"
    else:
        role_ctx = "assigned_professional"
        resp_type = "party_response"

    session.add(
        DisputeResponse(
            dispute_id=dispute.id,
            author_user_id=principal.user.id,
            author_role_context=role_ctx,
            response_type=resp_type,
            body=payload.body.strip(),
        )
    )
    await session.flush()

    target_uid = (
        project.investor_user_id
        if principal.user.id != project.investor_user_id
        else dispute.subject_professional_user_id
    )
    if target_uid and target_uid != principal.user.id:
        await emit_user_notification(
            session,
            user_id=target_uid,
            project_id=project.id,
            category=NotificationCategory.DISPUTE.value,
            title=f"New response on dispute {dispute.dispute_number}",
            body=payload.body.strip()[:180],
            action_url=f"/communications?projectId={project.id}",
        )

    await record_audit_event(
        session,
        action="disputes.response_posted",
        resource_type="dispute",
        resource_id=str(dispute.id),
        actor_user_id=principal.user.id,
        new_values={"role_context": role_ctx, "status": dispute.status},
        request=request,
    )
    await session.commit()
    loaded = await _load_dispute(session, dispute.id)
    return _serialize_dispute(loaded)


@router.post(
    "/disputes/{dispute_id}/evidence",
    response_model=DisputeDto,
    status_code=status.HTTP_201_CREATED,
    summary="Attach Private Document Vault evidence to an existing dispute",
)
async def attach_dispute_evidence(
    dispute_id: uuid.UUID,
    payload: AttachDisputeEvidenceRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> DisputeDto:
    dispute = await _load_dispute(session, dispute_id)
    await verify_project_write_access(session, project_id=dispute.project_id, principal=principal)
    doc_uuid = await _validate_project_document(
        session, project_id=dispute.project_id, raw_doc_id=payload.document_id
    )

    session.add(
        DisputeEvidence(
            dispute_id=dispute.id,
            submitted_by_user_id=principal.user.id,
            document_id=doc_uuid,
            evidence_note=payload.evidence_note.strip(),
        )
    )
    await record_audit_event(
        session,
        action="disputes.evidence_attached",
        resource_type="dispute",
        resource_id=str(dispute.id),
        actor_user_id=principal.user.id,
        new_values={"document_id": str(doc_uuid)},
        request=request,
    )
    await session.commit()
    loaded = await _load_dispute(session, dispute.id)
    return _serialize_dispute(loaded)


@router.get(
    "/admin/disputes",
    response_model=list[DisputeDto],
    summary="List platform disputes for Operations, Support, Compliance & Finance review",
)
async def list_admin_disputes(
    dispute_status: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    _principal: AuthenticatedPrincipal = Depends(require_any_role(*DISPUTE_STAFF_ROLES)),
    session: AsyncSession = Depends(get_db_session),
) -> list[DisputeDto]:
    stmt = (
        select(Dispute)
        .options(selectinload(Dispute.responses), selectinload(Dispute.evidence_items))
    )
    if dispute_status:
        stmt = stmt.where(Dispute.status == dispute_status)
    if severity:
        stmt = stmt.where(Dispute.severity == severity)
    items = (await session.scalars(stmt.order_by(Dispute.created_at.desc()))).all()
    return [_serialize_dispute(d) for d in items]


@router.post(
    "/admin/disputes/{dispute_id}/escalate",
    response_model=DisputeDto,
    summary="Escalate a dispute to Compliance/Senior Operations and optionally place payout hold",
)
async def escalate_dispute(
    dispute_id: uuid.UUID,
    payload: EscalateDisputeRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(*DISPUTE_STAFF_ROLES)),
    session: AsyncSession = Depends(get_db_session),
) -> DisputeDto:
    dispute = await _load_dispute(session, dispute_id)
    if dispute.status in {DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value}:
        raise DPHAppException(
            code="DISPUTE_ALREADY_RESOLVED",
            message="Resolved or closed disputes cannot be escalated.",
            status_code=status.HTTP_409_CONFLICT,
        )

    project = await load_project_with_relations(session, dispute.project_id)
    now = datetime.now(timezone.utc)
    dispute.status = DisputeStatus.ESCALATED.value
    dispute.escalated_at = now
    dispute.escalated_by_user_id = principal.user.id
    dispute.escalation_reason = payload.escalation_reason.strip()
    if payload.hold_project_payouts:
        dispute.hold_project_payouts = True
        if project.status != ProjectLifecycleStatus.DISPUTED.value:
            append_project_transition(
                session,
                project=project,
                to_status=ProjectLifecycleStatus.DISPUTED.value,
                actor_user_id=principal.user.id,
                notes=f"Dispute {dispute.dispute_number} escalated: {dispute.escalation_reason}",
            )

    session.add(
        DisputeResponse(
            dispute_id=dispute.id,
            author_user_id=principal.user.id,
            author_role_context="escalation_officer",
            response_type="escalation",
            body=dispute.escalation_reason,
        )
    )
    await emit_user_notification(
        session,
        user_id=project.investor_user_id,
        project_id=project.id,
        category=NotificationCategory.DISPUTE.value,
        title=f"Dispute {dispute.dispute_number} escalated",
        body=dispute.escalation_reason[:180],
        action_url=f"/communications?projectId={project.id}",
    )

    await record_audit_event(
        session,
        action="disputes.escalated",
        resource_type="dispute",
        resource_id=str(dispute.id),
        actor_user_id=principal.user.id,
        new_values={
            "status": dispute.status,
            "hold_project_payouts": dispute.hold_project_payouts,
        },
        request=request,
    )
    await session.commit()
    loaded = await _load_dispute(session, dispute.id)
    return _serialize_dispute(loaded)


@router.post(
    "/admin/disputes/{dispute_id}/resolve",
    response_model=DisputeDto,
    summary="Record formal Operations/Compliance resolution for a dispute",
)
async def resolve_dispute(
    dispute_id: uuid.UUID,
    payload: ResolveDisputeRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.OPERATIONS_MANAGER,
            SystemRole.COMPLIANCE_OFFICER,
            SystemRole.FINANCE_OFFICER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> DisputeDto:
    dispute = await _load_dispute(session, dispute_id)
    if dispute.status in {DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value}:
        raise DPHAppException(
            code="DISPUTE_ALREADY_RESOLVED",
            message="Dispute has already been resolved.",
            status_code=status.HTTP_409_CONFLICT,
        )

    project = await load_project_with_relations(session, dispute.project_id)
    now = datetime.now(timezone.utc)
    dispute.status = DisputeStatus.RESOLVED.value
    dispute.resolution_outcome = payload.resolution_outcome.value
    dispute.resolution_summary = payload.resolution_summary.strip()
    dispute.financial_action_note = (
        payload.financial_action_note.strip() if payload.financial_action_note else None
    )
    dispute.resolved_by_user_id = principal.user.id
    dispute.resolved_at = now
    if payload.release_payout_hold:
        dispute.hold_project_payouts = False

    session.add(
        DisputeResponse(
            dispute_id=dispute.id,
            author_user_id=principal.user.id,
            author_role_context="resolution_officer",
            response_type="resolution",
            body=(
                f"Resolution ({dispute.resolution_outcome}): {dispute.resolution_summary}"
                + (
                    f" | Financial Note: {dispute.financial_action_note}"
                    if dispute.financial_action_note
                    else ""
                )
            ),
        )
    )

    # Restore project to Active only if no other open payout-holding disputes exist
    if payload.release_payout_hold and project.status == ProjectLifecycleStatus.DISPUTED.value:
        other_holds = (
            await session.scalars(
                select(Dispute).where(
                    Dispute.project_id == project.id,
                    Dispute.id != dispute.id,
                    Dispute.hold_project_payouts.is_(True),
                    Dispute.status.notin_(
                        [DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value]
                    ),
                )
            )
        ).all()
        if not other_holds:
            append_project_transition(
                session,
                project=project,
                to_status=ProjectLifecycleStatus.ACTIVE.value,
                actor_user_id=principal.user.id,
                notes=f"Dispute {dispute.dispute_number} resolved ({dispute.resolution_outcome}); project resumed.",
            )

    await emit_user_notification(
        session,
        user_id=project.investor_user_id,
        project_id=project.id,
        category=NotificationCategory.DISPUTE.value,
        title=f"Dispute {dispute.dispute_number} resolved",
        body=dispute.resolution_summary[:180],
        action_url=f"/communications?projectId={project.id}",
    )
    if dispute.subject_professional_user_id:
        await emit_user_notification(
            session,
            user_id=dispute.subject_professional_user_id,
            project_id=project.id,
            category=NotificationCategory.DISPUTE.value,
            title=f"Dispute {dispute.dispute_number} resolved",
            body=dispute.resolution_summary[:180],
            action_url=f"/communications?projectId={project.id}",
        )

    await record_audit_event(
        session,
        action="disputes.resolved",
        resource_type="dispute",
        resource_id=str(dispute.id),
        actor_user_id=principal.user.id,
        new_values={
            "outcome": dispute.resolution_outcome,
            "release_payout_hold": payload.release_payout_hold,
        },
        request=request,
    )
    await session.commit()
    loaded = await _load_dispute(session, dispute.id)
    return _serialize_dispute(loaded)
