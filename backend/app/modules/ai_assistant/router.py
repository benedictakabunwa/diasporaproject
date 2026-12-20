"""AI-Assisted Advisory Endpoints (Section 15).

All endpoints enforce backend RBAC/project access, record audit logs, and
explicitly declare `advisory_only=True` & `requires_human_review=True`.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, get_current_principal
from app.core.exceptions import DPHAppException
from app.integrations.ai_adapter import AI_GUARDRAIL_DISCLAIMER, get_ai_adapter
from app.models.communication import Dispute, DisputeStatus
from app.models.execution import (
    BillOfQuantities,
    Document,
    MalwareScanStatus,
    ProjectMilestone,
    ProjectProgressUpdate,
)
from app.models.projects import ProjectBudget, ProjectProposal, ProjectRequest, Quotation
from app.modules.projects.access import verify_project_read_access
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/ai", tags=["AI Advisory Assistant"])


class ClassifyRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=10, max_length=4000)


class ProgressSummaryResponse(BaseModel):
    project_id: str
    provider_name: str
    is_stub: bool
    advisory_only: bool
    requires_human_review: bool = True
    delay_risk_level: str
    summary_text: str
    risk_indicators: list[str]
    recommended_next_steps: list[str]
    guardrail_disclaimer: str


class CostAnalysisResponse(BaseModel):
    project_id: str
    provider_name: str
    is_stub: bool
    advisory_only: bool
    requires_human_review: bool = True
    currency_code: str
    baseline_budget_amount: str | None
    quoted_total_amount: str | None
    variance_percentage: str | None
    anomalies: list[str]
    advisory_notes: str
    guardrail_disclaimer: str


class DocumentExtractionResponse(BaseModel):
    project_id: str
    document_id: str
    provider_name: str
    is_stub: bool
    advisory_only: bool
    requires_human_review: bool = True
    document_category: str
    extracted_fields: dict[str, Any]
    missing_or_unverified_warnings: list[str]
    guardrail_disclaimer: str


class ClassificationResponse(BaseModel):
    provider_name: str
    is_stub: bool
    advisory_only: bool
    requires_human_review: bool = True
    suggested_category_slug: str
    suggested_specialists: list[str]
    confidence_label: str
    rationale: str
    guardrail_disclaimer: str


class ProposalExplainResponse(BaseModel):
    project_id: str
    proposal_id: str
    provider_name: str
    is_stub: bool
    advisory_only: bool
    requires_human_review: bool = True
    plain_language_summary: str
    key_considerations: list[str]
    guardrail_disclaimer: str


@router.post(
    "/projects/{project_id}/progress-summary",
    response_model=ProgressSummaryResponse,
    summary="Generate investor-friendly progress summary and delay risk indicators (Advisory Only)",
)
async def ai_project_progress_summary(
    project_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProgressSummaryResponse:
    project = await verify_project_read_access(session, project_id=project_id, principal=principal)
    milestones = (
        await session.scalars(
            select(ProjectMilestone)
            .where(ProjectMilestone.project_id == project.id)
            .order_by(ProjectMilestone.sequence_number.asc())
        )
    ).all()
    updates = (
        await session.scalars(
            select(ProjectProgressUpdate)
            .where(ProjectProgressUpdate.project_id == project.id)
            .order_by(ProjectProgressUpdate.created_at.desc())
        )
    ).all()
    open_disputes = (
        await session.scalars(
            select(Dispute).where(
                Dispute.project_id == project.id,
                Dispute.status.notin_([DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value]),
            )
        )
    ).all()

    adapter = get_ai_adapter()
    result = await adapter.summarize_project_progress(
        project_code=project.project_code,
        project_title=project.title,
        project_status=project.status,
        milestones=[
            {
                "title": m.title,
                "status": m.status,
                "scheduled_due_date": m.scheduled_due_date,
            }
            for m in milestones
        ],
        progress_updates=[
            {"headline": u.headline, "progress_percentage": u.progress_percentage}
            for u in updates
        ],
        open_disputes_count=len(open_disputes),
    )
    await record_audit_event(
        session,
        action="ai.progress_summary_generated",
        resource_type="project",
        resource_id=str(project.id),
        actor_user_id=principal.user.id,
        new_values={"provider": result.provider_name, "delay_risk_level": result.delay_risk_level},
        request=request,
    )
    await session.commit()
    return ProgressSummaryResponse(
        project_id=str(project.id),
        provider_name=result.provider_name,
        is_stub=result.is_stub,
        advisory_only=result.advisory_only,
        delay_risk_level=result.delay_risk_level,
        summary_text=result.summary_text,
        risk_indicators=result.risk_indicators,
        recommended_next_steps=result.recommended_next_steps,
        guardrail_disclaimer=result.guardrail_disclaimer,
    )


@router.post(
    "/projects/{project_id}/cost-analysis",
    response_model=CostAnalysisResponse,
    summary="Analyze project quotations & BOQs for unusual cost variations using exact Decimal math",
)
async def ai_project_cost_analysis(
    project_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> CostAnalysisResponse:
    project = await verify_project_read_access(session, project_id=project_id, principal=principal)
    quotations = (
        await session.scalars(
            select(Quotation)
            .join(ProjectProposal, ProjectProposal.id == Quotation.proposal_id)
            .where(ProjectProposal.project_id == project.id)
        )
    ).all()
    boqs = (
        await session.scalars(
            select(BillOfQuantities).where(BillOfQuantities.project_id == project.id)
        )
    ).all()

    budget = await session.scalar(
        select(ProjectBudget).where(ProjectBudget.project_id == project.id)
    )
    baseline_budget = budget.baseline_ceiling_amount if budget else None
    if baseline_budget is None and project.project_request_id:
        req = await session.scalar(
            select(ProjectRequest).where(ProjectRequest.id == project.project_request_id)
        )
        baseline_budget = req.estimated_budget_amount if req else None

    adapter = get_ai_adapter()
    result = await adapter.analyze_cost_variations(
        currency_code=project.currency_code,
        baseline_budget=baseline_budget,
        quotations=[{"total_amount": q.total_amount} for q in quotations],
        boqs=[{"total_amount": b.total_amount} for b in boqs],
    )
    await record_audit_event(
        session,
        action="ai.cost_analysis_generated",
        resource_type="project",
        resource_id=str(project.id),
        actor_user_id=principal.user.id,
        new_values={"provider": result.provider_name, "anomalies_count": len(result.anomalies)},
        request=request,
    )
    await session.commit()
    return CostAnalysisResponse(
        project_id=str(project.id),
        provider_name=result.provider_name,
        is_stub=result.is_stub,
        advisory_only=result.advisory_only,
        currency_code=result.currency_code,
        baseline_budget_amount=result.baseline_budget_amount,
        quoted_total_amount=result.quoted_total_amount,
        variance_percentage=result.variance_percentage,
        anomalies=result.anomalies,
        advisory_notes=result.advisory_notes,
        guardrail_disclaimer=result.guardrail_disclaimer,
    )


@router.post(
    "/projects/{project_id}/documents/{document_id}/extract",
    response_model=DocumentExtractionResponse,
    summary="Extract advisory fields from a clean Private Vault document (never certifies legal/licence validity)",
)
async def ai_extract_document(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentExtractionResponse:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    doc = await session.scalar(
        select(Document)
        .where(Document.id == document_id, Document.project_id == project_id)
        .options(selectinload(Document.versions))
    )
    if doc is None:
        raise DPHAppException(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found in this project.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    latest = doc.versions[-1] if doc.versions else None
    if latest is None or latest.malware_scan_status != MalwareScanStatus.CLEAN.value:
        raise DPHAppException(
            code="DOCUMENT_QUARANTINED_OR_UNSCANNED",
            message="AI extraction is blocked on unscanned or quarantined Vault documents.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    adapter = get_ai_adapter()
    result = await adapter.extract_document_fields(
        category=doc.category,
        title=doc.title,
        original_filename=latest.original_filename,
        mime_type=latest.mime_type,
        size_bytes=latest.size_bytes,
    )
    await record_audit_event(
        session,
        action="ai.document_extracted",
        resource_type="document",
        resource_id=str(doc.id),
        actor_user_id=principal.user.id,
        new_values={"provider": result.provider_name},
        request=request,
    )
    await session.commit()
    return DocumentExtractionResponse(
        project_id=str(project_id),
        document_id=str(doc.id),
        provider_name=result.provider_name,
        is_stub=result.is_stub,
        advisory_only=result.advisory_only,
        document_category=result.document_category,
        extracted_fields=result.extracted_fields,
        missing_or_unverified_warnings=result.missing_or_unverified_warnings,
        guardrail_disclaimer=result.guardrail_disclaimer,
    )


@router.post(
    "/requests/classify",
    response_model=ClassificationResponse,
    summary="Advisory classification of a project request description into category & specialist disciplines",
)
async def ai_classify_request(
    payload: ClassifyRequestPayload,
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> ClassificationResponse:
    adapter = get_ai_adapter()
    result = await adapter.classify_project_request(
        title=payload.title,
        description=payload.description,
    )
    return ClassificationResponse(
        provider_name=result.provider_name,
        is_stub=result.is_stub,
        advisory_only=result.advisory_only,
        suggested_category_slug=result.suggested_category_slug,
        suggested_specialists=result.suggested_specialists,
        confidence_label=result.confidence_label,
        rationale=result.rationale,
        guardrail_disclaimer=result.guardrail_disclaimer,
    )


@router.post(
    "/projects/{project_id}/proposals/{proposal_id}/explain",
    response_model=ProposalExplainResponse,
    summary="Generate an investor-friendly plain-language explanation of a proposal (Advisory Only)",
)
async def ai_explain_proposal(
    project_id: uuid.UUID,
    proposal_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProposalExplainResponse:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    proposal = await session.scalar(
        select(ProjectProposal)
        .where(ProjectProposal.id == proposal_id, ProjectProposal.project_id == project_id)
        .options(selectinload(ProjectProposal.quotation))
    )
    if proposal is None:
        raise DPHAppException(
            code="PROPOSAL_NOT_FOUND",
            message="Proposal not found in this project.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    adapter = get_ai_adapter()
    quote_str = (
        f"{proposal.quotation.total_amount} {proposal.quotation.currency_code}"
        if proposal.quotation
        else "No quotation attached"
    )
    item_count = len(proposal.quotation.line_items) if proposal.quotation else 0
    return ProposalExplainResponse(
        project_id=str(project_id),
        proposal_id=str(proposal.id),
        provider_name=adapter.provider_name,
        is_stub=adapter.is_stub,
        advisory_only=True,
        plain_language_summary=(
            f"Proposal ({proposal.proposed_role}) estimates {proposal.estimated_duration_days} days "
            f"with a quoted total of {quote_str} across {item_count} line item(s). "
            f"Scope summary: {proposal.executive_summary}"
        ),
        key_considerations=[
            "Verify that all major material specifications and quantities are itemized in the BOQ.",
            "Ensure milestone payments remain tied to independent inspection sign-off.",
        ],
        guardrail_disclaimer=AI_GUARDRAIL_DISCLAIMER,
    )
