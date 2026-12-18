"""Verified Professional Proposals, Itemised Decimal Quotations, and Investor Selection API."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, get_current_principal, require_any_role
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.models.projects import (
    AssignmentStatus,
    BudgetItem,
    ProjectBudget,
    ProjectLifecycleStatus,
    ProjectMember,
    ProjectProposal,
    ProposalStatus,
    Quotation,
)
from app.modules.projects.access import (
    MONEY_QUANT,
    append_project_transition,
    format_decimal_4,
    load_project_with_relations,
    parse_positive_decimal_money,
    require_verified_professional,
    verify_project_owning_investor,
    verify_project_read_access,
)
from app.modules.proposals.schemas import (
    InvestorProposalDecisionRequest,
    ProjectProposalDto,
    QuotationDto,
    QuotationLineItemDto,
    SubmitProposalAndQuotationRequest,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Proposals & Quotations"])


def _serialize_proposal(prop: ProjectProposal) -> ProjectProposalDto:
    q = prop.quotation
    return ProjectProposalDto(
        proposal_id=str(prop.id),
        project_id=str(prop.project_id),
        professional_profile_id=str(prop.professional_profile_id),
        submitted_by_user_id=str(prop.submitted_by_user_id),
        proposed_role=prop.proposed_role,
        executive_summary=prop.executive_summary,
        approach_and_deliverables=prop.approach_and_deliverables,
        estimated_duration_days=prop.estimated_duration_days,
        total_quoted_amount=format_decimal_4(prop.total_quoted_amount),
        currency_code=prop.currency_code,
        status=prop.status,
        investor_decision_notes=prop.investor_decision_notes,
        decided_at=prop.decided_at.isoformat() if prop.decided_at else None,
        created_at=prop.created_at.isoformat(),
        quotation=(
            QuotationDto(
                quotation_id=str(q.id),
                reference_number=q.reference_number,
                subtotal_amount=format_decimal_4(q.subtotal_amount),
                tax_amount=format_decimal_4(q.tax_amount),
                total_amount=format_decimal_4(q.total_amount),
                currency_code=q.currency_code,
                validity_days=q.validity_days,
                line_items=[QuotationLineItemDto(**li) for li in q.line_items],
            )
            if q
            else None
        ),
    )


@router.post(
    "/projects/{project_id}/proposals",
    response_model=ProjectProposalDto,
    status_code=status.HTTP_201_CREATED,
    summary="Verified Professional submits a Proposal and Itemised Decimal Quotation",
)
async def submit_project_proposal(
    project_id: uuid.UUID,
    payload: SubmitProposalAndQuotationRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.PROFESSIONAL)),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectProposalDto:
    prof = await require_verified_professional(session, user_id=principal.user.id)
    project = await load_project_with_relations(session, project_id)

    if project.investor_user_id == principal.user.id:
        raise DPHAppException(
            code="SELF_BIDDING_PROHIBITED",
            message="Project owners cannot submit professional bids on their own projects.",
            status_code=status.HTTP_409_CONFLICT,
        )

    if project.status not in {
        ProjectLifecycleStatus.AWAITING_PROPOSALS.value,
        ProjectLifecycleStatus.PROPOSAL_RECEIVED.value,
    }:
        raise DPHAppException(
            code="PROJECT_NOT_ACCEPTING_PROPOSALS",
            message=f"Project is currently '{project.status}' and not accepting proposals.",
            status_code=status.HTTP_409_CONFLICT,
        )

    currency = payload.currency_code.upper()
    if currency != project.currency_code:
        raise DPHAppException(
            code="CURRENCY_MISMATCH",
            message=(
                f"Quotation currency ({currency}) must match project ledger currency "
                f"({project.currency_code}) to prevent mixed-currency balances."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Exact Decimal line-item computation (zero floats)
    subtotal = Decimal("0.0000")
    normalized_items: list[dict[str, str]] = []
    for idx, item in enumerate(payload.line_items):
        qty = parse_positive_decimal_money(item.quantity, f"line_items[{idx}].quantity")
        unit_price = parse_positive_decimal_money(item.unit_price, f"line_items[{idx}].unit_price")
        line_total = (qty * unit_price).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        subtotal += line_total
        normalized_items.append(
            {
                "description": item.description.strip(),
                "unit": item.unit.strip(),
                "quantity": format_decimal_4(qty),
                "unit_price": format_decimal_4(unit_price),
                "line_total": format_decimal_4(line_total),
            }
        )

    tax_dec = parse_positive_decimal_money(payload.tax_amount, "tax_amount", allow_zero=True)
    total_amount = (subtotal + tax_dec).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)

    proposal = ProjectProposal(
        project_id=project.id,
        professional_profile_id=prof.id,
        submitted_by_user_id=principal.user.id,
        proposed_role=payload.proposed_role,
        executive_summary=payload.executive_summary.strip(),
        approach_and_deliverables=payload.approach_and_deliverables.strip(),
        estimated_duration_days=payload.estimated_duration_days,
        total_quoted_amount=total_amount,
        currency_code=currency,
        status=ProposalStatus.SUBMITTED.value,
    )
    session.add(proposal)
    await session.flush()

    quote_ref = f"QTN-{project.country_iso}-{secrets.token_hex(4).upper()}"
    quotation = Quotation(
        proposal_id=proposal.id,
        reference_number=quote_ref,
        subtotal_amount=subtotal,
        tax_amount=tax_dec,
        total_amount=total_amount,
        currency_code=currency,
        validity_days=payload.validity_days,
        line_items=normalized_items,
    )
    session.add(quotation)

    if project.status == ProjectLifecycleStatus.AWAITING_PROPOSALS.value:
        append_project_transition(
            session,
            project=project,
            to_status=ProjectLifecycleStatus.PROPOSAL_RECEIVED.value,
            actor_user_id=principal.user.id,
            notes=f"Initial proposal & quotation {quote_ref} submitted ({format_decimal_4(total_amount)} {currency}).",
        )

    await record_audit_event(
        session,
        action="proposals.submitted",
        resource_type="project_proposal",
        resource_id=str(proposal.id),
        actor_user_id=principal.user.id,
        new_values={
            "project_id": str(project.id),
            "quotation_reference": quote_ref,
            "total_amount": format_decimal_4(total_amount),
            "currency_code": currency,
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(ProjectProposal)
        .where(ProjectProposal.id == proposal.id)
        .options(selectinload(ProjectProposal.quotation))
    )
    assert reloaded is not None
    return _serialize_proposal(reloaded)


@router.get(
    "/projects/{project_id}/proposals",
    response_model=list[ProjectProposalDto],
    summary="List proposals & itemised quotations submitted on a project",
)
async def list_project_proposals(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProjectProposalDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)

    items = (
        await session.scalars(
            select(ProjectProposal)
            .where(ProjectProposal.project_id == project_id)
            .options(selectinload(ProjectProposal.quotation))
            .order_by(ProjectProposal.created_at.desc())
        )
    ).all()
    return [_serialize_proposal(p) for p in items]


@router.get(
    "/proposals/mine",
    response_model=list[ProjectProposalDto],
    summary="List proposals submitted by the authenticated professional",
)
async def list_my_submitted_proposals(
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.PROFESSIONAL)),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProjectProposalDto]:
    items = (
        await session.scalars(
            select(ProjectProposal)
            .where(ProjectProposal.submitted_by_user_id == principal.user.id)
            .options(selectinload(ProjectProposal.quotation))
            .order_by(ProjectProposal.created_at.desc())
        )
    ).all()
    return [_serialize_proposal(p) for p in items]


@router.post(
    "/projects/{project_id}/proposals/{proposal_id}/decision",
    response_model=ProjectProposalDto,
    summary="Owning Investor accepts or rejects a Proposal (triggers assignment & budget commitment)",
)
async def decide_on_proposal(
    project_id: uuid.UUID,
    proposal_id: uuid.UUID,
    payload: InvestorProposalDecisionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectProposalDto:
    project = await verify_project_owning_investor(
        session, project_id=project_id, principal=principal
    )

    proposal = await session.scalar(
        select(ProjectProposal)
        .where(
            ProjectProposal.id == proposal_id,
            ProjectProposal.project_id == project.id,
        )
        .options(selectinload(ProjectProposal.quotation))
    )
    if proposal is None:
        raise DPHAppException(
            code="PROPOSAL_NOT_FOUND",
            message="Proposal not found on this project.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if proposal.status != ProposalStatus.SUBMITTED.value:
        raise DPHAppException(
            code="PROPOSAL_ALREADY_DECIDED",
            message=f"Proposal is already '{proposal.status}'.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(timezone.utc)
    proposal.status = payload.decision
    proposal.investor_decision_notes = payload.decision_notes.strip()
    proposal.decided_at = now

    if payload.decision == ProposalStatus.ACCEPTED.value:
        # 1. Ensure ProjectMember assignment exists for the selected professional
        existing_member = await session.scalar(
            select(ProjectMember).where(
                ProjectMember.project_id == project.id,
                ProjectMember.user_id == proposal.submitted_by_user_id,
                ProjectMember.assigned_role == proposal.proposed_role,
            )
        )
        if existing_member is None:
            session.add(
                ProjectMember(
                    project_id=project.id,
                    user_id=proposal.submitted_by_user_id,
                    assigned_role=proposal.proposed_role,
                    assignment_status=AssignmentStatus.INVITED.value,
                    scope_of_responsibility=proposal.executive_summary,
                    is_read_only=False,
                    can_approve_payments=False,
                    assigned_by_user_id=principal.user.id,
                )
            )

        # 2. Record committed BudgetItem on the ProjectBudget using exact Decimal arithmetic
        budget = await session.scalar(
            select(ProjectBudget).where(ProjectBudget.project_id == project.id)
        )
        if budget is not None:
            session.add(
                BudgetItem(
                    budget_id=budget.id,
                    proposal_id=proposal.id,
                    cost_category=proposal.proposed_role,
                    description=proposal.executive_summary,
                    allocated_amount=proposal.total_quoted_amount,
                    committed_amount=proposal.total_quoted_amount,
                    disbursed_amount=Decimal("0.0000"),
                    currency_code=project.currency_code,
                )
            )
            budget.total_allocated_amount = (
                Decimal(budget.total_allocated_amount) + Decimal(proposal.total_quoted_amount)
            ).quantize(MONEY_QUANT)
            budget.total_committed_amount = (
                Decimal(budget.total_committed_amount) + Decimal(proposal.total_quoted_amount)
            ).quantize(MONEY_QUANT)

        # 3. Advance project lifecycle to `contract_preparation`
        if project.status in {
            ProjectLifecycleStatus.AWAITING_PROPOSALS.value,
            ProjectLifecycleStatus.PROPOSAL_RECEIVED.value,
            ProjectLifecycleStatus.AWAITING_APPROVAL.value,
        }:
            append_project_transition(
                session,
                project=project,
                to_status=ProjectLifecycleStatus.CONTRACT_PREPARATION.value,
                actor_user_id=principal.user.id,
                notes=(
                    f"Investor accepted proposal {proposal.id} for role '{proposal.proposed_role}' "
                    f"({format_decimal_4(proposal.total_quoted_amount)} {proposal.currency_code})."
                ),
            )

    await record_audit_event(
        session,
        action="proposals.investor_decision",
        resource_type="project_proposal",
        resource_id=str(proposal.id),
        actor_user_id=principal.user.id,
        new_values={"decision": proposal.status, "project_id": str(project.id)},
        request=request,
    )
    await session.commit()
    return _serialize_proposal(proposal)
