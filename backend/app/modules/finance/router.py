"""Project Financial Summaries, Double-Entry Ledger History, Partner Funding Confirmations,
FX Rate Snapshots, Invoices, Receipts, and Admin Financial Reporting API.
"""

from __future__ import annotations

import secrets
import uuid
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_any_role,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.integrations.financial_partner import get_financial_partner_adapter
from app.models.finance import (
    EntrySide,
    ExchangeRateSnapshot,
    FinancialAccount,
    FinancialAccountType,
    Invoice,
    LedgerTransaction,
    LedgerTransactionType,
    PaymentInstruction,
    Receipt,
    Reconciliation,
    ReconciliationStatus,
)
from app.models.projects import ProjectBudget, ProjectLifecycleStatus
from app.modules.projects.access import (
    ADMIN_SLUGS,
    append_project_transition,
    format_decimal_4,
    parse_positive_decimal_money,
    require_verified_professional,
    verify_project_read_access,
)
from app.services.audit_service import record_audit_event
from app.services.ledger_service import (
    JournalLineSpec,
    compute_project_account_balances,
    post_balanced_journal_transaction,
)

router = APIRouter(tags=["Financial Management & Double-Entry Ledger"])


class ConfirmPartnerFundingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: str = Field(description="Exact decimal string confirmed in project currency")
    currency_code: str = Field(min_length=3, max_length=3)
    partner_deposit_reference: str = Field(min_length=4, max_length=120)
    original_remittance_currency: str | None = Field(default=None, min_length=3, max_length=3)
    recorded_exchange_rate: str | None = Field(
        default=None, description="Optional 8-decimal FX rate when remitted from diaspora currency"
    )


class LedgerEntryDto(BaseModel):
    entry_id: str
    account_code: str
    account_type: str
    entry_side: str
    amount: str
    currency_code: str


class LedgerTransactionDto(BaseModel):
    transaction_id: str
    project_id: str
    idempotency_key: str
    transaction_type: str
    reference_type: str
    reference_id: str
    reverses_transaction_id: str | None
    currency_code: str
    description: str
    is_sandbox: bool
    created_at: str
    entries: list[LedgerEntryDto]


class ProjectFinancialSummaryDto(BaseModel):
    project_id: str
    project_code: str
    currency_code: str
    payment_provider_mode: str
    live_payments_enabled: bool
    is_sandbox_environment: bool
    baseline_budget_amount: str
    committed_budget_amount: str
    disbursed_budget_amount: str
    partner_custody_balance: str
    unreserved_funding_equity: str
    authorized_milestone_payable: str
    is_accounting_equation_balanced: bool


class CreateInvoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    milestone_id: str | None = None
    amount: str
    currency_code: str = Field(min_length=3, max_length=3)
    description: str = Field(min_length=5, max_length=1000)
    vault_document_id: str | None = None


class InvoiceDto(BaseModel):
    invoice_id: str
    project_id: str
    milestone_id: str | None
    invoice_number: str
    amount: str
    currency_code: str
    description: str
    status: str
    created_at: str


class ReceiptDto(BaseModel):
    receipt_id: str
    project_id: str
    payment_instruction_id: str
    receipt_number: str
    amount: str
    currency_code: str
    partner_reference: str
    is_sandbox: bool
    issued_at: str


class AdminFinancialGovernanceReportDto(BaseModel):
    live_payments_enabled: bool
    payment_provider_mode: str
    total_ledger_transactions: int
    total_payment_instructions: int
    open_reconciliation_exceptions: int
    confirmed_payout_totals_by_currency: dict[str, str]


async def _serialize_ledger_tx(
    session: AsyncSession, tx: LedgerTransaction
) -> LedgerTransactionDto:
    acct_ids = [e.account_id for e in tx.entries]
    accts = (
        await session.scalars(select(FinancialAccount).where(FinancialAccount.id.in_(acct_ids)))
    ).all()
    acct_map = {a.id: a for a in accts}

    return LedgerTransactionDto(
        transaction_id=str(tx.id),
        project_id=str(tx.project_id),
        idempotency_key=tx.idempotency_key,
        transaction_type=tx.transaction_type,
        reference_type=tx.reference_type,
        reference_id=tx.reference_id,
        reverses_transaction_id=(
            str(tx.reverses_transaction_id) if tx.reverses_transaction_id else None
        ),
        currency_code=tx.currency_code,
        description=tx.description,
        is_sandbox=tx.is_sandbox,
        created_at=tx.created_at.isoformat(),
        entries=[
            LedgerEntryDto(
                entry_id=str(e.id),
                account_code=acct_map[e.account_id].account_code,
                account_type=acct_map[e.account_id].account_type,
                entry_side=e.entry_side,
                amount=format_decimal_4(e.amount),
                currency_code=e.currency_code,
            )
            for e in tx.entries
        ],
    )


@router.post(
    "/projects/{project_id}/finance/partner-funding",
    response_model=LedgerTransactionDto,
    status_code=status.HTTP_201_CREATED,
    summary="Record Licensed Financial Partner funding confirmation into the Double-Entry Ledger (Idempotent)",
)
async def record_partner_funding_confirmation(
    project_id: uuid.UUID,
    payload: ConfirmPartnerFundingRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> LedgerTransactionDto:
    if not idempotency_key:
        raise DPHAppException(
            code="IDEMPOTENCY_KEY_REQUIRED",
            message="Header 'Idempotency-Key' is mandatory for all financial postings.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="FUNDING_CONFIRMATION_FORBIDDEN",
            message="Only the owning Investor, Finance Officer, or Operations team may record partner funding confirmations.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    adapter = get_financial_partner_adapter()
    amt = parse_positive_decimal_money(payload.amount, "amount")

    fx_snapshot_id: uuid.UUID | None = None
    if payload.original_remittance_currency and payload.recorded_exchange_rate:
        try:
            fx_rate = Decimal(payload.recorded_exchange_rate)
            if fx_rate <= Decimal("0"):
                raise ValueError("FX rate must be positive.")
        except (InvalidOperation, ValueError) as exc:
            raise DPHAppException(
                code="INVALID_EXCHANGE_RATE",
                message="recorded_exchange_rate must be a positive decimal string.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

        snap = ExchangeRateSnapshot(
            base_currency=payload.original_remittance_currency.upper(),
            quote_currency=payload.currency_code.upper(),
            exchange_rate=fx_rate,
            rate_source=adapter.provider_name,
            is_sandbox_rate=adapter.is_sandbox,
        )
        session.add(snap)
        await session.flush()
        fx_snapshot_id = snap.id

    tx, was_replayed = await post_balanced_journal_transaction(
        session,
        project=project,
        idempotency_key=idempotency_key,
        transaction_type=LedgerTransactionType.PARTNER_FUNDING_CONFIRMED.value,
        reference_type="partner_funding_deposit",
        reference_id=payload.partner_deposit_reference.strip(),
        currency_code=payload.currency_code,
        description=(
            f"{'[SANDBOX] ' if adapter.is_sandbox else ''}Licensed partner funding confirmed "
            f"({payload.partner_deposit_reference.strip()})"
        ),
        lines=[
            JournalLineSpec(
                account_type=FinancialAccountType.PARTNER_CUSTODY_MIRROR,
                side=EntrySide.DEBIT,
                amount=amt,
            ),
            JournalLineSpec(
                account_type=FinancialAccountType.PROJECT_FUNDING_EQUITY,
                side=EntrySide.CREDIT,
                amount=amt,
            ),
        ],
        is_sandbox=adapter.is_sandbox,
        posted_by_user_id=principal.user.id,
        exchange_rate_snapshot_id=fx_snapshot_id,
    )

    if not was_replayed:
        if project.status == ProjectLifecycleStatus.AWAITING_FUNDING.value:
            append_project_transition(
                session,
                project=project,
                to_status=ProjectLifecycleStatus.ACTIVE.value,
                actor_user_id=principal.user.id,
                notes=(
                    f"Partner funding ({format_decimal_4(amt)} {project.currency_code}) confirmed; "
                    "project execution activated."
                ),
            )
        await record_audit_event(
            session,
            action="finance.partner_funding_recorded",
            resource_type="ledger_transaction",
            resource_id=str(tx.id),
            actor_user_id=principal.user.id,
            new_values={
                "amount": format_decimal_4(amt),
                "currency_code": project.currency_code,
                "is_sandbox": adapter.is_sandbox,
            },
            request=request,
        )
        await session.commit()

    return await _serialize_ledger_tx(session, tx)


@router.get(
    "/projects/{project_id}/finance/summary",
    response_model=ProjectFinancialSummaryDto,
    summary="Get non-custodial Double-Entry financial summary and accounting balance verification",
)
async def get_project_financial_summary(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectFinancialSummaryDto:
    settings = get_settings()
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    budget = await session.scalar(
        select(ProjectBudget).where(ProjectBudget.project_id == project.id)
    )
    balances = await compute_project_account_balances(session, project)
    await session.commit()

    return ProjectFinancialSummaryDto(
        project_id=str(project.id),
        project_code=project.project_code,
        currency_code=project.currency_code,
        payment_provider_mode=settings.PAYMENT_PROVIDER_MODE,
        live_payments_enabled=settings.LIVE_PAYMENTS_ENABLED,
        is_sandbox_environment=(not settings.LIVE_PAYMENTS_ENABLED),
        baseline_budget_amount=(
            format_decimal_4(budget.baseline_ceiling_amount) if budget else "0.0000"
        ),
        committed_budget_amount=(
            format_decimal_4(budget.total_committed_amount) if budget else "0.0000"
        ),
        disbursed_budget_amount=(
            format_decimal_4(budget.total_disbursed_amount) if budget else "0.0000"
        ),
        partner_custody_balance=format_decimal_4(balances.partner_custody_balance),
        unreserved_funding_equity=format_decimal_4(balances.unreserved_funding_equity),
        authorized_milestone_payable=format_decimal_4(balances.authorized_milestone_payable),
        is_accounting_equation_balanced=balances.is_accounting_equation_balanced,
    )


@router.get(
    "/projects/{project_id}/finance/ledger",
    response_model=list[LedgerTransactionDto],
    summary="List chronological immutable Double-Entry Ledger transactions for a project",
)
async def list_project_ledger_transactions(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[LedgerTransactionDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    txs = (
        await session.scalars(
            select(LedgerTransaction)
            .where(LedgerTransaction.project_id == project_id)
            .options(selectinload(LedgerTransaction.entries))
            .order_by(LedgerTransaction.created_at.desc())
        )
    ).all()
    return [await _serialize_ledger_tx(session, tx) for tx in txs]


@router.post(
    "/projects/{project_id}/invoices",
    response_model=InvoiceDto,
    status_code=status.HTTP_201_CREATED,
    summary="Assigned Verified Professional submits a Milestone Invoice",
)
async def create_project_invoice(
    project_id: uuid.UUID,
    payload: CreateInvoiceRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InvoiceDto:
    await require_verified_professional(session, user_id=principal.user.id)
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )

    currency = payload.currency_code.upper()
    if currency != project.currency_code:
        raise DPHAppException(
            code="CURRENCY_MISMATCH",
            message=f"Invoice currency ({currency}) must match project currency ({project.currency_code}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    amt = parse_positive_decimal_money(payload.amount, "amount")
    ms_uuid = uuid.UUID(payload.milestone_id) if payload.milestone_id else None
    doc_uuid = uuid.UUID(payload.vault_document_id) if payload.vault_document_id else None
    inv_num = f"INV-{project.country_iso}-{secrets.token_hex(4).upper()}"

    inv = Invoice(
        project_id=project.id,
        milestone_id=ms_uuid,
        issued_by_user_id=principal.user.id,
        invoice_number=inv_num,
        amount=amt,
        currency_code=currency,
        description=payload.description.strip(),
        status="submitted",
        vault_document_id=doc_uuid,
    )
    session.add(inv)
    await session.flush()

    await record_audit_event(
        session,
        action="finance.invoice_submitted",
        resource_type="invoice",
        resource_id=str(inv.id),
        actor_user_id=principal.user.id,
        new_values={"invoice_number": inv_num, "amount": format_decimal_4(amt)},
        request=request,
    )
    await session.commit()

    return InvoiceDto(
        invoice_id=str(inv.id),
        project_id=str(inv.project_id),
        milestone_id=str(inv.milestone_id) if inv.milestone_id else None,
        invoice_number=inv.invoice_number,
        amount=format_decimal_4(inv.amount),
        currency_code=inv.currency_code,
        description=inv.description,
        status=inv.status,
        created_at=inv.created_at.isoformat(),
    )


@router.get(
    "/projects/{project_id}/receipts",
    response_model=list[ReceiptDto],
    summary="List immutable payment confirmation receipts for a project",
)
async def list_project_receipts(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ReceiptDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(Receipt)
            .where(Receipt.project_id == project_id)
            .order_by(Receipt.issued_at.desc())
        )
    ).all()
    return [
        ReceiptDto(
            receipt_id=str(r.id),
            project_id=str(r.project_id),
            payment_instruction_id=str(r.payment_instruction_id),
            receipt_number=r.receipt_number,
            amount=format_decimal_4(r.amount),
            currency_code=r.currency_code,
            partner_reference=r.partner_reference,
            is_sandbox=r.is_sandbox,
            issued_at=r.issued_at.isoformat(),
        )
        for r in items
    ]


@router.get(
    "/admin/finance/report",
    response_model=AdminFinancialGovernanceReportDto,
    summary="Real-data Financial Governance & Reconciliation Report (Strictly Per-Currency)",
)
async def get_admin_financial_report(
    _principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.FINANCE_OFFICER,
            SystemRole.COMPLIANCE_OFFICER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> AdminFinancialGovernanceReportDto:
    settings = get_settings()
    tx_count = int((await session.scalar(select(func.count(LedgerTransaction.id)))) or 0)
    pi_count = int((await session.scalar(select(func.count(PaymentInstruction.id)))) or 0)
    exc_count = int(
        (
            await session.scalar(
                select(func.count(Reconciliation.id)).where(
                    Reconciliation.status == ReconciliationStatus.EXCEPTION_FLAGGED.value
                )
            )
        )
        or 0
    )

    # Aggregate confirmed payouts strictly per currency without mixing balances
    receipts = (await session.scalars(select(Receipt))).all()
    totals_by_curr: dict[str, Decimal] = {}
    for r in receipts:
        totals_by_curr[r.currency_code] = totals_by_curr.get(
            r.currency_code, Decimal("0.0000")
        ) + Decimal(r.amount)

    return AdminFinancialGovernanceReportDto(
        live_payments_enabled=settings.LIVE_PAYMENTS_ENABLED,
        payment_provider_mode=settings.PAYMENT_PROVIDER_MODE,
        total_ledger_transactions=tx_count,
        total_payment_instructions=pi_count,
        open_reconciliation_exceptions=exc_count,
        confirmed_payout_totals_by_currency={
            curr: format_decimal_4(val) for curr, val in sorted(totals_by_curr.items())
        },
    )
