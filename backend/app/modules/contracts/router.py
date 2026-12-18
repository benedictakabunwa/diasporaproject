"""Project Budgets, Budget Line Items, and Dual-Party Versioned Contracts API."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Request, status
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
from app.models.projects import (
    AssignmentStatus,
    BudgetItem,
    BudgetStatus,
    Contract,
    ContractStatus,
    ContractVersion,
    ProjectBudget,
    ProjectLifecycleStatus,
    ProjectMember,
)
from app.modules.contracts.schemas import (
    AddBudgetItemRequest,
    AmendContractVersionRequest,
    BudgetItemDto,
    ContractDetailDto,
    ContractVersionDto,
    CreateContractRequest,
    ProjectBudgetDetailDto,
)
from app.modules.projects.access import (
    ADMIN_SLUGS,
    MONEY_QUANT,
    append_project_transition,
    format_decimal_4,
    load_project_with_relations,
    parse_positive_decimal_money,
    require_verified_professional,
    verify_project_owning_investor,
    verify_project_read_access,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Project Budgets & Contracts"])


def _serialize_budget(budget: ProjectBudget) -> ProjectBudgetDetailDto:
    remaining = (
        Decimal(budget.baseline_ceiling_amount) - Decimal(budget.total_committed_amount)
    ).quantize(MONEY_QUANT)
    return ProjectBudgetDetailDto(
        budget_id=str(budget.id),
        project_id=str(budget.project_id),
        currency_code=budget.currency_code,
        baseline_ceiling_amount=format_decimal_4(budget.baseline_ceiling_amount),
        total_allocated_amount=format_decimal_4(budget.total_allocated_amount),
        total_committed_amount=format_decimal_4(budget.total_committed_amount),
        total_disbursed_amount=format_decimal_4(budget.total_disbursed_amount),
        remaining_uncommitted_ceiling=format_decimal_4(remaining),
        status=budget.status,
        approved_at=budget.approved_at.isoformat() if budget.approved_at else None,
        items=[
            BudgetItemDto(
                item_id=str(it.id),
                proposal_id=str(it.proposal_id) if it.proposal_id else None,
                cost_category=it.cost_category,
                description=it.description,
                allocated_amount=format_decimal_4(it.allocated_amount),
                committed_amount=format_decimal_4(it.committed_amount),
                disbursed_amount=format_decimal_4(it.disbursed_amount),
                currency_code=it.currency_code,
            )
            for it in budget.items
        ],
    )


def _serialize_contract(contract: Contract) -> ContractDetailDto:
    return ContractDetailDto(
        contract_id=str(contract.id),
        project_id=str(contract.project_id),
        proposal_id=str(contract.proposal_id) if contract.proposal_id else None,
        professional_user_id=str(contract.professional_user_id),
        contract_number=contract.contract_number,
        title=contract.title,
        contract_value=format_decimal_4(contract.contract_value),
        currency_code=contract.currency_code,
        current_version_number=contract.current_version_number,
        status=contract.status,
        professional_accepted_at=(
            contract.professional_accepted_at.isoformat()
            if contract.professional_accepted_at
            else None
        ),
        investor_approved_at=(
            contract.investor_approved_at.isoformat() if contract.investor_approved_at else None
        ),
        versions=[
            ContractVersionDto(
                version_number=v.version_number,
                scope_and_deliverables=v.scope_and_deliverables,
                payment_terms_summary=v.payment_terms_summary,
                document_vault_reference=v.document_vault_reference,
                professional_signed_at=(
                    v.professional_signed_at.isoformat() if v.professional_signed_at else None
                ),
                investor_signed_at=(
                    v.investor_signed_at.isoformat() if v.investor_signed_at else None
                ),
                created_at=v.created_at.isoformat(),
            )
            for v in contract.versions
        ],
    )


@router.get(
    "/projects/{project_id}/budget",
    response_model=ProjectBudgetDetailDto,
    summary="Inspect Project Budget allocations, commitments, and disbursements",
)
async def get_project_budget(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectBudgetDetailDto:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    budget = await session.scalar(
        select(ProjectBudget)
        .where(ProjectBudget.project_id == project_id)
        .options(selectinload(ProjectBudget.items))
    )
    if budget is None:
        raise DPHAppException(
            code="BUDGET_NOT_FOUND",
            message="Project budget record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _serialize_budget(budget)


@router.post(
    "/projects/{project_id}/budget/items",
    response_model=ProjectBudgetDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Owning Investor adds a planned cost allocation item to the Project Budget",
)
async def add_project_budget_item(
    project_id: uuid.UUID,
    payload: AddBudgetItemRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectBudgetDetailDto:
    project = await verify_project_owning_investor(
        session, project_id=project_id, principal=principal
    )
    budget = await session.scalar(
        select(ProjectBudget)
        .where(ProjectBudget.project_id == project.id)
        .options(selectinload(ProjectBudget.items))
    )
    if budget is None:
        raise DPHAppException(
            code="BUDGET_NOT_FOUND",
            message="Project budget record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    alloc = parse_positive_decimal_money(payload.allocated_amount, "allocated_amount")
    session.add(
        BudgetItem(
            budget_id=budget.id,
            proposal_id=None,
            cost_category=payload.cost_category.strip(),
            description=payload.description.strip(),
            allocated_amount=alloc,
            committed_amount=Decimal("0.0000"),
            disbursed_amount=Decimal("0.0000"),
            currency_code=budget.currency_code,
        )
    )
    budget.total_allocated_amount = (
        Decimal(budget.total_allocated_amount) + alloc
    ).quantize(MONEY_QUANT)

    await record_audit_event(
        session,
        action="budgets.item_added",
        resource_type="project_budget",
        resource_id=str(budget.id),
        actor_user_id=principal.user.id,
        new_values={
            "cost_category": payload.cost_category,
            "allocated_amount": format_decimal_4(alloc),
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(ProjectBudget)
        .where(ProjectBudget.id == budget.id)
        .options(selectinload(ProjectBudget.items))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_budget(reloaded)


@router.post(
    "/projects/{project_id}/budget/approve",
    response_model=ProjectBudgetDetailDto,
    summary="Owning Investor formally approves the Project Budget baseline",
)
async def approve_project_budget(
    project_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectBudgetDetailDto:
    project = await verify_project_owning_investor(
        session, project_id=project_id, principal=principal
    )
    budget = await session.scalar(
        select(ProjectBudget)
        .where(ProjectBudget.project_id == project.id)
        .options(selectinload(ProjectBudget.items))
    )
    if budget is None:
        raise DPHAppException(
            code="BUDGET_NOT_FOUND",
            message="Project budget record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    budget.status = BudgetStatus.APPROVED.value
    budget.approved_by_user_id = principal.user.id
    budget.approved_at = datetime.now(timezone.utc)

    await record_audit_event(
        session,
        action="budgets.approved",
        resource_type="project_budget",
        resource_id=str(budget.id),
        actor_user_id=principal.user.id,
        new_values={"status": budget.status},
        request=request,
    )
    await session.commit()
    return _serialize_budget(budget)


@router.post(
    "/projects/{project_id}/contracts",
    response_model=ContractDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Prepare a Versioned Project Contract (Version 1) for an assigned Verified Professional",
)
async def create_project_contract(
    project_id: uuid.UUID,
    payload: CreateContractRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ContractDetailDto:
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="CONTRACT_PREPARATION_FORBIDDEN",
            message="Only the owning Investor or Operations team may prepare a project contract.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    currency = payload.currency_code.upper()
    if currency != project.currency_code:
        raise DPHAppException(
            code="CURRENCY_MISMATCH",
            message=f"Contract currency ({currency}) must match project currency ({project.currency_code}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        prof_user_id = uuid.UUID(payload.professional_user_id)
        prop_uuid = uuid.UUID(payload.proposal_id) if payload.proposal_id else None
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_UUID",
            message="Invalid UUID supplied for professional_user_id or proposal_id.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    await require_verified_professional(session, user_id=prof_user_id)
    val_dec = parse_positive_decimal_money(payload.contract_value, "contract_value")

    contract_num = f"CTR-{project.country_iso}-{secrets.token_hex(4).upper()}"
    contract = Contract(
        project_id=project.id,
        proposal_id=prop_uuid,
        professional_user_id=prof_user_id,
        contract_number=contract_num,
        title=payload.title.strip(),
        contract_value=val_dec,
        currency_code=currency,
        current_version_number=1,
        status=ContractStatus.AWAITING_PROFESSIONAL_ACCEPTANCE.value,
    )
    session.add(contract)
    await session.flush()

    session.add(
        ContractVersion(
            contract_id=contract.id,
            version_number=1,
            scope_and_deliverables=payload.scope_and_deliverables.strip(),
            payment_terms_summary=payload.payment_terms_summary.strip(),
            document_vault_reference=payload.document_vault_reference,
            created_by_user_id=principal.user.id,
        )
    )

    await record_audit_event(
        session,
        action="contracts.created",
        resource_type="contract",
        resource_id=str(contract.id),
        actor_user_id=principal.user.id,
        new_values={
            "contract_number": contract_num,
            "contract_value": format_decimal_4(val_dec),
            "currency_code": currency,
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(Contract)
        .where(Contract.id == contract.id)
        .options(selectinload(Contract.versions))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_contract(reloaded)


@router.get(
    "/projects/{project_id}/contracts",
    response_model=list[ContractDetailDto],
    summary="List contracts and immutable version histories for a project",
)
async def list_project_contracts(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ContractDetailDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(Contract)
            .where(Contract.project_id == project_id)
            .options(selectinload(Contract.versions))
            .order_by(Contract.created_at.desc())
        )
    ).all()
    return [_serialize_contract(c) for c in items]


@router.post(
    "/contracts/{contract_id}/versions",
    response_model=ContractDetailDto,
    status_code=status.HTTP_201_CREATED,
    summary="Append a new ContractVersion (resets dual-party sign-off for the amended terms)",
)
async def amend_contract_version(
    contract_id: uuid.UUID,
    payload: AmendContractVersionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ContractDetailDto:
    contract = await session.scalar(
        select(Contract)
        .where(Contract.id == contract_id)
        .options(selectinload(Contract.versions))
    )
    if contract is None:
        raise DPHAppException(
            code="CONTRACT_NOT_FOUND",
            message="Contract not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    project = await load_project_with_relations(session, contract.project_id)
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="CONTRACT_AMENDMENT_FORBIDDEN",
            message="Only the owning Investor or Operations team may issue a new contract version.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    next_ver = contract.current_version_number + 1
    contract.current_version_number = next_ver
    contract.status = ContractStatus.AWAITING_PROFESSIONAL_ACCEPTANCE.value
    contract.professional_accepted_at = None
    contract.investor_approved_at = None

    session.add(
        ContractVersion(
            contract_id=contract.id,
            version_number=next_ver,
            scope_and_deliverables=payload.scope_and_deliverables.strip(),
            payment_terms_summary=payload.payment_terms_summary.strip(),
            document_vault_reference=payload.document_vault_reference,
            created_by_user_id=principal.user.id,
        )
    )

    await record_audit_event(
        session,
        action="contracts.version_created",
        resource_type="contract",
        resource_id=str(contract.id),
        actor_user_id=principal.user.id,
        new_values={"version_number": next_ver},
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(Contract)
        .where(Contract.id == contract.id)
        .options(selectinload(Contract.versions))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_contract(reloaded)


@router.post(
    "/contracts/{contract_id}/professional-accept",
    response_model=ContractDetailDto,
    summary="Assigned Verified Professional accepts the current contract version",
)
async def professional_accept_contract(
    contract_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ContractDetailDto:
    contract = await session.scalar(
        select(Contract)
        .where(Contract.id == contract_id)
        .options(selectinload(Contract.versions))
    )
    if contract is None:
        raise DPHAppException(
            code="CONTRACT_NOT_FOUND",
            message="Contract not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if contract.professional_user_id != principal.user.id:
        raise DPHAppException(
            code="NOT_CONTRACT_COUNTERPARTY",
            message="Only the named professional counterparty may accept this contract.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    await require_verified_professional(session, user_id=principal.user.id)

    now = datetime.now(timezone.utc)
    current_v = next(
        v for v in contract.versions if v.version_number == contract.current_version_number
    )
    current_v.professional_signed_at = now
    contract.professional_accepted_at = now

    if contract.investor_approved_at:
        contract.status = ContractStatus.EXECUTED.value
    else:
        contract.status = ContractStatus.AWAITING_INVESTOR_APPROVAL.value

    # Confirm any pending ProjectMember assignment for this professional on the project
    members = (
        await session.scalars(
            select(ProjectMember).where(
                ProjectMember.project_id == contract.project_id,
                ProjectMember.user_id == principal.user.id,
            )
        )
    ).all()
    for m in members:
        if m.assignment_status == AssignmentStatus.INVITED.value:
            m.assignment_status = AssignmentStatus.ACCEPTED.value
            m.accepted_at = now

    await record_audit_event(
        session,
        action="contracts.professional_accepted",
        resource_type="contract",
        resource_id=str(contract.id),
        actor_user_id=principal.user.id,
        new_values={"version_number": contract.current_version_number, "status": contract.status},
        request=request,
    )
    await session.commit()
    return _serialize_contract(contract)


@router.post(
    "/contracts/{contract_id}/investor-approve",
    response_model=ContractDetailDto,
    summary="Owning Investor approves the current contract version (executes contract & advances project to Awaiting Funding)",
)
async def investor_approve_contract(
    contract_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ContractDetailDto:
    contract = await session.scalar(
        select(Contract)
        .where(Contract.id == contract_id)
        .options(selectinload(Contract.versions))
    )
    if contract is None:
        raise DPHAppException(
            code="CONTRACT_NOT_FOUND",
            message="Contract not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    project = await verify_project_owning_investor(
        session, project_id=contract.project_id, principal=principal
    )

    if contract.professional_accepted_at is None:
        raise DPHAppException(
            code="PROFESSIONAL_ACCEPTANCE_REQUIRED_FIRST",
            message="The assigned professional must accept the current contract terms before final execution.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(timezone.utc)
    current_v = next(
        v for v in contract.versions if v.version_number == contract.current_version_number
    )
    current_v.investor_signed_at = now
    contract.investor_approved_at = now
    contract.status = ContractStatus.EXECUTED.value

    if project.status == ProjectLifecycleStatus.CONTRACT_PREPARATION.value:
        append_project_transition(
            session,
            project=project,
            to_status=ProjectLifecycleStatus.AWAITING_FUNDING.value,
            actor_user_id=principal.user.id,
            notes=(
                f"Contract {contract.contract_number} (v{contract.current_version_number}) "
                "executed by both parties; awaiting licensed financial partner funding confirmation."
            ),
        )

    await record_audit_event(
        session,
        action="contracts.investor_approved_and_executed",
        resource_type="contract",
        resource_id=str(contract.id),
        actor_user_id=principal.user.id,
        new_values={"version_number": contract.current_version_number, "status": contract.status},
        request=request,
    )
    await session.commit()
    return _serialize_contract(contract)
