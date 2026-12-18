"""Double-Entry Accounting Ledger Service (Section 9).

Enforces:
1. Exact `Decimal` (`Numeric(19, 4)`) arithmetic — zero floating-point calculations.
2. Balanced postings: `SUM(DEBIT) == SUM(CREDIT)` on every `LedgerTransaction`.
3. Single-currency purity per journal transaction and account (never mixes currencies).
4. Strict idempotency on `idempotency_key`.
5. Accounting identity proof: `partner_custody_mirror == project_funding_equity + milestone_payable_authorized`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import DPHAppException
from app.models.finance import (
    EntrySide,
    FinancialAccount,
    FinancialAccountType,
    LedgerEntry,
    LedgerTransaction,
)
from app.models.projects import Project
from app.modules.projects.access import MONEY_QUANT, parse_positive_decimal_money


@dataclass(frozen=True)
class JournalLineSpec:
    account_type: FinancialAccountType
    side: EntrySide
    amount: Decimal


@dataclass(frozen=True)
class ProjectLedgerBalanceSummary:
    currency_code: str
    partner_custody_balance: Decimal
    unreserved_funding_equity: Decimal
    authorized_milestone_payable: Decimal
    is_accounting_equation_balanced: bool


ACCOUNT_DEFINITIONS: tuple[tuple[FinancialAccountType, EntrySide], ...] = (
    (FinancialAccountType.PARTNER_CUSTODY_MIRROR, EntrySide.DEBIT),
    (FinancialAccountType.PROJECT_FUNDING_EQUITY, EntrySide.CREDIT),
    (FinancialAccountType.MILESTONE_PAYABLE_AUTHORIZED, EntrySide.CREDIT),
)


async def ensure_project_chart_of_accounts(
    session: AsyncSession, project: Project
) -> dict[FinancialAccountType, FinancialAccount]:
    """Idempotently provision the project's single-currency double-entry accounts."""
    existing = (
        await session.scalars(
            select(FinancialAccount).where(
                FinancialAccount.project_id == project.id,
                FinancialAccount.currency_code == project.currency_code,
            )
        )
    ).all()
    by_type = {FinancialAccountType(a.account_type): a for a in existing}

    for acct_type, normal_side in ACCOUNT_DEFINITIONS:
        if acct_type not in by_type:
            acct = FinancialAccount(
                project_id=project.id,
                account_code=f"{project.project_code}:{acct_type.value}:{project.currency_code}",
                account_type=acct_type.value,
                normal_side=normal_side.value,
                currency_code=project.currency_code,
                is_active=True,
            )
            session.add(acct)
            by_type[acct_type] = acct

    await session.flush()
    return by_type


async def post_balanced_journal_transaction(
    session: AsyncSession,
    *,
    project: Project,
    idempotency_key: str,
    transaction_type: str,
    reference_type: str,
    reference_id: str,
    currency_code: str,
    description: str,
    lines: list[JournalLineSpec],
    is_sandbox: bool,
    posted_by_user_id: uuid.UUID | None,
    reverses_transaction_id: uuid.UUID | None = None,
    exchange_rate_snapshot_id: uuid.UUID | None = None,
) -> tuple[LedgerTransaction, bool]:
    """Post an immutable double-entry transaction, returning `(transaction, was_idempotent_replay)`."""
    cleaned_key = idempotency_key.strip()
    if len(cleaned_key) < 8:
        raise DPHAppException(
            code="INVALID_IDEMPOTENCY_KEY",
            message="Idempotency-Key header must be at least 8 characters (UUIDv4 recommended).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    existing_tx = await session.scalar(
        select(LedgerTransaction)
        .where(LedgerTransaction.idempotency_key == cleaned_key)
        .options(selectinload(LedgerTransaction.entries))
    )
    if existing_tx is not None:
        return existing_tx, True

    currency = currency_code.upper()
    if currency != project.currency_code:
        raise DPHAppException(
            code="CURRENCY_MISMATCH",
            message=(
                f"Ledger transaction currency ({currency}) must match project currency "
                f"({project.currency_code}) to prevent mixed-currency balances."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if len(lines) < 2:
        raise DPHAppException(
            code="INVALID_JOURNAL_LINES",
            message="A double-entry journal transaction requires at least two entry lines.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    debit_sum = Decimal("0.0000")
    credit_sum = Decimal("0.0000")
    for line in lines:
        amt = parse_positive_decimal_money(line.amount, f"ledger.{line.account_type.value}")
        if line.side == EntrySide.DEBIT:
            debit_sum = (debit_sum + amt).quantize(MONEY_QUANT)
        else:
            credit_sum = (credit_sum + amt).quantize(MONEY_QUANT)

    if debit_sum != credit_sum:
        raise DPHAppException(
            code="UNBALANCED_LEDGER_TRANSACTION",
            message=f"Double-entry invariant violated: total debits ({debit_sum}) != total credits ({credit_sum}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    accounts = await ensure_project_chart_of_accounts(session, project)

    tx = LedgerTransaction(
        project_id=project.id,
        idempotency_key=cleaned_key,
        transaction_type=transaction_type,
        reference_type=reference_type,
        reference_id=reference_id,
        reverses_transaction_id=reverses_transaction_id,
        exchange_rate_snapshot_id=exchange_rate_snapshot_id,
        currency_code=currency,
        description=description.strip(),
        is_sandbox=is_sandbox,
        posted_by_user_id=posted_by_user_id,
    )
    session.add(tx)
    await session.flush()

    for line in lines:
        acct = accounts[line.account_type]
        session.add(
            LedgerEntry(
                transaction_id=tx.id,
                account_id=acct.id,
                entry_side=line.side.value,
                amount=Decimal(line.amount).quantize(MONEY_QUANT),
                currency_code=currency,
            )
        )

    await session.flush()
    reloaded = await session.scalar(
        select(LedgerTransaction)
        .where(LedgerTransaction.id == tx.id)
        .options(selectinload(LedgerTransaction.entries))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return reloaded, False


async def compute_project_account_balances(
    session: AsyncSession, project: Project
) -> ProjectLedgerBalanceSummary:
    """Compute exact Decimal balances across all double-entry accounts for a project."""
    accounts = await ensure_project_chart_of_accounts(session, project)
    acct_ids = [a.id for a in accounts.values()]

    entries = (
        await session.scalars(select(LedgerEntry).where(LedgerEntry.account_id.in_(acct_ids)))
    ).all()

    by_id = {a.id: a for a in accounts.values()}
    raw_debits: dict[str, Decimal] = {t.value: Decimal("0.0000") for t, _ in ACCOUNT_DEFINITIONS}
    raw_credits: dict[str, Decimal] = {t.value: Decimal("0.0000") for t, _ in ACCOUNT_DEFINITIONS}

    for entry in entries:
        acct = by_id[entry.account_id]
        amt = Decimal(entry.amount).quantize(MONEY_QUANT)
        if entry.entry_side == EntrySide.DEBIT.value:
            raw_debits[acct.account_type] = (raw_debits[acct.account_type] + amt).quantize(MONEY_QUANT)
        else:
            raw_credits[acct.account_type] = (raw_credits[acct.account_type] + amt).quantize(MONEY_QUANT)

    custody_type = FinancialAccountType.PARTNER_CUSTODY_MIRROR.value
    equity_type = FinancialAccountType.PROJECT_FUNDING_EQUITY.value
    payable_type = FinancialAccountType.MILESTONE_PAYABLE_AUTHORIZED.value

    # Asset account normal side = DEBIT (Debits - Credits)
    partner_custody_balance = (raw_debits[custody_type] - raw_credits[custody_type]).quantize(
        MONEY_QUANT
    )
    # Liability / Equity accounts normal side = CREDIT (Credits - Debits)
    unreserved_funding_equity = (raw_credits[equity_type] - raw_debits[equity_type]).quantize(
        MONEY_QUANT
    )
    authorized_milestone_payable = (raw_credits[payable_type] - raw_debits[payable_type]).quantize(
        MONEY_QUANT
    )

    is_balanced = partner_custody_balance == (
        unreserved_funding_equity + authorized_milestone_payable
    ).quantize(MONEY_QUANT)

    return ProjectLedgerBalanceSummary(
        currency_code=project.currency_code,
        partner_custody_balance=partner_custody_balance,
        unreserved_funding_equity=unreserved_funding_equity,
        authorized_milestone_payable=authorized_milestone_payable,
        is_accounting_equation_balanced=is_balanced,
    )
