"""8-Stage Milestone Payment Orchestration, Sandbox Partner Submission, HMAC-Verified Webhooks,
Compensating Reversals/Refunds, and Financial Reconciliation API (Section 9).
"""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_any_role,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.integrations.financial_partner import (
    get_financial_partner_adapter,
    verify_partner_webhook_signature,
)
from app.models.communication import Dispute, DisputeStatus
from app.models.execution import MilestoneStatus, ProjectMilestone
from app.models.finance import (
    EntrySide,
    FinancialAccountType,
    LedgerTransaction,
    LedgerTransactionType,
    PaymentInstruction,
    PaymentInstructionStatus,
    PaymentReference,
    Receipt,
    Reconciliation,
    ReconciliationStatus,
)
from app.models.projects import AssignmentStatus, ProjectBudget, ProjectLifecycleStatus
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
from app.services.ledger_service import (
    JournalLineSpec,
    compute_project_account_balances,
    post_balanced_journal_transaction,
)

router = APIRouter(tags=["Payment Orchestration, Webhooks & Reconciliation"])


class AuthorizeMilestonePaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    beneficiary_user_id: str


class ReversePaymentInstructionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=2000)


class PartnerWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_event_id: str = Field(min_length=4, max_length=120)
    event_type: str = Field(description="e.g. 'payment.settled' or 'payment.failed'")
    partner_reference: str = Field(min_length=4, max_length=120)
    amount: str
    currency_code: str = Field(min_length=3, max_length=3)


class ReconcilePaymentInstructionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_instruction_id: str
    statement_reference: str = Field(min_length=4, max_length=120)
    statement_amount: str
    currency_code: str = Field(min_length=3, max_length=3)
    notes: str = Field(default="", max_length=1000)


class PaymentInstructionDto(BaseModel):
    instruction_id: str
    project_id: str
    milestone_id: str
    beneficiary_user_id: str
    authorized_by_user_id: str
    instruction_number: str
    amount: str
    currency_code: str
    provider_name: str
    partner_reference: str | None
    is_sandbox: bool
    status: str
    submitted_to_partner_at: str | None
    confirmed_at: str | None
    reconciled_at: str | None
    reversed_at: str | None
    failure_or_reversal_reason: str | None
    created_at: str


class ReconciliationDto(BaseModel):
    reconciliation_id: str
    project_id: str
    payment_instruction_id: str
    statement_reference: str
    statement_amount: str
    ledger_amount: str
    variance_amount: str
    currency_code: str
    status: str
    notes: str
    is_sandbox: bool
    reconciled_at: str


def _serialize_instruction(pi: PaymentInstruction) -> PaymentInstructionDto:
    return PaymentInstructionDto(
        instruction_id=str(pi.id),
        project_id=str(pi.project_id),
        milestone_id=str(pi.milestone_id),
        beneficiary_user_id=str(pi.beneficiary_user_id),
        authorized_by_user_id=str(pi.authorized_by_user_id),
        instruction_number=pi.instruction_number,
        amount=format_decimal_4(pi.amount),
        currency_code=pi.currency_code,
        provider_name=pi.provider_name,
        partner_reference=pi.partner_reference,
        is_sandbox=pi.is_sandbox,
        status=pi.status,
        submitted_to_partner_at=(
            pi.submitted_to_partner_at.isoformat() if pi.submitted_to_partner_at else None
        ),
        confirmed_at=pi.confirmed_at.isoformat() if pi.confirmed_at else None,
        reconciled_at=pi.reconciled_at.isoformat() if pi.reconciled_at else None,
        reversed_at=pi.reversed_at.isoformat() if pi.reversed_at else None,
        failure_or_reversal_reason=pi.failure_or_reversal_reason,
        created_at=pi.created_at.isoformat(),
    )


@router.post(
    "/milestones/{milestone_id}/payment-instructions",
    response_model=PaymentInstructionDto,
    status_code=status.HTTP_201_CREATED,
    summary="Authorize & submit Milestone Payment Instruction to Licensed Partner (Stages 5 & 6 — Idempotent)",
)
async def authorize_and_submit_milestone_payment(
    milestone_id: uuid.UUID,
    payload: AuthorizeMilestonePaymentRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaymentInstructionDto:
    if not idempotency_key or len(idempotency_key.strip()) < 8:
        raise DPHAppException(
            code="IDEMPOTENCY_KEY_REQUIRED",
            message="Header 'Idempotency-Key' (min 8 chars) is mandatory for payment instructions.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    cleaned_idem = idempotency_key.strip()

    # Idempotent replay check BEFORE mutating state
    existing_pi = await session.scalar(
        select(PaymentInstruction).where(PaymentInstruction.idempotency_key == cleaned_idem)
    )
    if existing_pi is not None:
        return _serialize_instruction(existing_pi)

    ms = await session.scalar(select(ProjectMilestone).where(ProjectMilestone.id == milestone_id))
    if ms is None:
        raise DPHAppException(
            code="MILESTONE_NOT_FOUND",
            message="Milestone not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    project = await verify_project_owning_investor(
        session, project_id=ms.project_id, principal=principal
    )

    # CRITICAL GUARD (Section 13): Block milestone payouts while an active payout-holding dispute exists
    active_hold_dispute = await session.scalar(
        select(Dispute).where(
            Dispute.project_id == project.id,
            Dispute.hold_project_payouts.is_(True),
            Dispute.status.notin_([DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value]),
        )
    )
    if active_hold_dispute is not None or project.status == ProjectLifecycleStatus.DISPUTED.value:
        raise DPHAppException(
            code="PROJECT_UNDER_DISPUTE_HOLD",
            message=(
                "Milestone payment authorization is blocked while an active payout-holding dispute "
                "is open on this project. Resolve the dispute through Operations first."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    # CRITICAL GATE (Section 9): Never release funds unless Stages 1–4 (work -> inspection -> investor_approved) completed
    if ms.status != MilestoneStatus.INVESTOR_APPROVED.value:
        raise DPHAppException(
            code="MILESTONE_NOT_INVESTOR_APPROVED",
            message=(
                f"Payment instruction requires milestone status 'investor_approved' "
                f"(after independent inspection), but current status is '{ms.status}'."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    try:
        beneficiary_uuid = uuid.UUID(payload.beneficiary_user_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_BENEFICIARY_ID",
            message="beneficiary_user_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    await require_verified_professional(session, user_id=beneficiary_uuid)
    is_assigned_pro = any(
        m.user_id == beneficiary_uuid
        and not m.is_read_only
        and m.assigned_role != "independent_inspector"
        and m.assignment_status in {AssignmentStatus.INVITED.value, AssignmentStatus.ACCEPTED.value}
        for m in project.members
    )
    if not is_assigned_pro:
        raise DPHAppException(
            code="BENEFICIARY_NOT_ASSIGNED_TO_PROJECT",
            message="Payment beneficiary must be an active execution professional assigned to this project.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    balances = await compute_project_account_balances(session, project)
    payout_amount = Decimal(ms.allocated_amount).quantize(MONEY_QUANT)
    if balances.unreserved_funding_equity < payout_amount:
        raise DPHAppException(
            code="INSUFFICIENT_CONFIRMED_PARTNER_FUNDING",
            message=(
                f"Available confirmed partner funding ({format_decimal_4(balances.unreserved_funding_equity)} "
                f"{project.currency_code}) is insufficient for milestone payout "
                f"({format_decimal_4(payout_amount)} {project.currency_code})."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    adapter = get_financial_partner_adapter()
    inst_number = f"PAY-{project.country_iso}-{secrets.token_hex(4).upper()}"

    # Stage 5: Authorize Payment & Post Balanced Double-Entry Liability Reservation
    pi = PaymentInstruction(
        project_id=project.id,
        milestone_id=ms.id,
        beneficiary_user_id=beneficiary_uuid,
        authorized_by_user_id=principal.user.id,
        idempotency_key=cleaned_idem,
        instruction_number=inst_number,
        amount=payout_amount,
        currency_code=project.currency_code,
        provider_name=adapter.provider_name,
        is_sandbox=adapter.is_sandbox,
        status=PaymentInstructionStatus.PAYMENT_AUTHORIZED.value,
    )
    session.add(pi)
    await session.flush()

    await post_balanced_journal_transaction(
        session,
        project=project,
        idempotency_key=f"ledger:auth:{cleaned_idem}",
        transaction_type=LedgerTransactionType.MILESTONE_PAYMENT_AUTHORIZED.value,
        reference_type="payment_instruction",
        reference_id=str(pi.id),
        currency_code=project.currency_code,
        description=(
            f"{'[SANDBOX] ' if adapter.is_sandbox else ''}Authorized milestone #{ms.sequence_number} "
            f"payment instruction {inst_number}"
        ),
        lines=[
            JournalLineSpec(
                account_type=FinancialAccountType.PROJECT_FUNDING_EQUITY,
                side=EntrySide.DEBIT,
                amount=payout_amount,
            ),
            JournalLineSpec(
                account_type=FinancialAccountType.MILESTONE_PAYABLE_AUTHORIZED,
                side=EntrySide.CREDIT,
                amount=payout_amount,
            ),
        ],
        is_sandbox=adapter.is_sandbox,
        posted_by_user_id=principal.user.id,
    )

    # Stage 6: Submit Authorized Instruction to Licensed Partner Adapter
    partner_res = await adapter.submit_payment_instruction(
        idempotency_key=cleaned_idem,
        instruction_id=str(pi.id),
        amount=payout_amount,
        currency_code=project.currency_code,
        beneficiary_reference=str(beneficiary_uuid),
    )

    now = datetime.now(timezone.utc)
    pi.partner_reference = partner_res.partner_reference
    pi.status = PaymentInstructionStatus.INSTRUCTION_SUBMITTED.value
    pi.submitted_to_partner_at = now
    ms.status = MilestoneStatus.PAYMENT_AUTHORIZED.value

    session.add(
        PaymentReference(
            payment_instruction_id=pi.id,
            provider_name=partner_res.provider_name,
            partner_reference=partner_res.partner_reference,
            provider_event_id=f"submit:{cleaned_idem}",
            event_type="instruction.submitted",
            webhook_signature_verified=False,
            is_sandbox=partner_res.is_sandbox,
        )
    )

    append_project_transition(
        session,
        project=project,
        to_status=ProjectLifecycleStatus.PAYMENT_PROCESSING.value,
        actor_user_id=principal.user.id,
        notes=(
            f"Payment instruction {inst_number} submitted to {partner_res.provider_name} "
            f"(ref: {partner_res.partner_reference}, sandbox={partner_res.is_sandbox})."
        ),
    )

    await record_audit_event(
        session,
        action="payments.instruction_submitted",
        resource_type="payment_instruction",
        resource_id=str(pi.id),
        actor_user_id=principal.user.id,
        new_values={
            "instruction_number": inst_number,
            "partner_reference": partner_res.partner_reference,
            "amount": format_decimal_4(payout_amount),
            "is_sandbox": partner_res.is_sandbox,
        },
        request=request,
    )
    await session.commit()
    return _serialize_instruction(pi)


@router.get(
    "/projects/{project_id}/payments",
    response_model=list[PaymentInstructionDto],
    summary="List Milestone Payment Instructions and 8-stage status for a project",
)
async def list_project_payment_instructions(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[PaymentInstructionDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(PaymentInstruction)
            .where(PaymentInstruction.project_id == project_id)
            .order_by(PaymentInstruction.created_at.desc())
        )
    ).all()
    return [_serialize_instruction(i) for i in items]


@router.post(
    "/payments/webhooks/partner",
    summary="HMAC-SHA256 Verified Financial Partner Webhook Receiver (Stage 7: Payment Confirmed)",
)
async def handle_financial_partner_webhook(
    request: Request,
    signature: str | None = Header(default=None, alias="X-DPH-Partner-Signature"),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, object]:
    raw_body = await request.body()
    if not verify_partner_webhook_signature(raw_body, signature):
        raise DPHAppException(
            code="INVALID_WEBHOOK_SIGNATURE",
            message="Cryptographic HMAC-SHA256 webhook signature verification failed.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        parsed_json = json.loads(raw_body.decode("utf-8"))
        payload = PartnerWebhookPayload(**parsed_json)
    except Exception as exc:  # noqa: BLE001
        raise DPHAppException(
            code="MALFORMED_WEBHOOK_PAYLOAD",
            message="Webhook body failed schema validation.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    # Idempotent webhook event deduplication
    existing_event = await session.scalar(
        select(PaymentReference).where(
            PaymentReference.provider_event_id == payload.provider_event_id
        )
    )
    if existing_event is not None:
        return {"status": "duplicate_event_ignored", "idempotent_replay": True}

    pi = await session.scalar(
        select(PaymentInstruction).where(
            PaymentInstruction.partner_reference == payload.partner_reference
        )
    )
    if pi is None:
        raise DPHAppException(
            code="PAYMENT_REFERENCE_NOT_FOUND",
            message="No matching PaymentInstruction found for partner_reference.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    webhook_amt = parse_positive_decimal_money(payload.amount, "amount")
    if webhook_amt != Decimal(pi.amount).quantize(MONEY_QUANT) or (
        payload.currency_code.upper() != pi.currency_code
    ):
        raise DPHAppException(
            code="WEBHOOK_AMOUNT_OR_CURRENCY_MISMATCH",
            message="Webhook settlement amount or currency does not match authorized instruction.",
            status_code=status.HTTP_409_CONFLICT,
        )

    project = await load_project_with_relations(session, pi.project_id)
    ms = await session.scalar(
        select(ProjectMilestone).where(ProjectMilestone.id == pi.milestone_id)
    )
    now = datetime.now(timezone.utc)

    session.add(
        PaymentReference(
            payment_instruction_id=pi.id,
            provider_name=pi.provider_name,
            partner_reference=payload.partner_reference,
            provider_event_id=payload.provider_event_id,
            event_type=payload.event_type,
            webhook_signature_verified=True,
            is_sandbox=pi.is_sandbox,
        )
    )

    if payload.event_type == "payment.settled":
        # Stage 7: Post Balanced Disbursement Settlement (DR milestone_payable_authorized, CR partner_custody_mirror)
        await post_balanced_journal_transaction(
            session,
            project=project,
            idempotency_key=f"ledger:settle:{payload.provider_event_id}",
            transaction_type=LedgerTransactionType.PARTNER_DISBURSEMENT_SETTLED.value,
            reference_type="payment_instruction",
            reference_id=str(pi.id),
            currency_code=pi.currency_code,
            description=(
                f"{'[SANDBOX] ' if pi.is_sandbox else ''}Partner disbursement settled "
                f"({payload.partner_reference})"
            ),
            lines=[
                JournalLineSpec(
                    account_type=FinancialAccountType.MILESTONE_PAYABLE_AUTHORIZED,
                    side=EntrySide.DEBIT,
                    amount=webhook_amt,
                ),
                JournalLineSpec(
                    account_type=FinancialAccountType.PARTNER_CUSTODY_MIRROR,
                    side=EntrySide.CREDIT,
                    amount=webhook_amt,
                ),
            ],
            is_sandbox=pi.is_sandbox,
            posted_by_user_id=None,
        )

        pi.status = PaymentInstructionStatus.PAYMENT_CONFIRMED.value
        pi.confirmed_at = now
        if ms is not None:
            ms.status = MilestoneStatus.PAYMENT_CONFIRMED.value

        budget = await session.scalar(
            select(ProjectBudget).where(ProjectBudget.project_id == project.id)
        )
        if budget is not None:
            budget.total_disbursed_amount = (
                Decimal(budget.total_disbursed_amount) + webhook_amt
            ).quantize(MONEY_QUANT)

        rcp_num = f"RCP-{project.country_iso}-{secrets.token_hex(4).upper()}"
        session.add(
            Receipt(
                project_id=project.id,
                payment_instruction_id=pi.id,
                receipt_number=rcp_num,
                amount=webhook_amt,
                currency_code=pi.currency_code,
                partner_reference=payload.partner_reference,
                is_sandbox=pi.is_sandbox,
            )
        )

        append_project_transition(
            session,
            project=project,
            to_status=ProjectLifecycleStatus.ACTIVE.value,
            actor_user_id=None,
            notes=f"Partner confirmed settlement of {pi.instruction_number} (receipt {rcp_num}).",
        )
    elif payload.event_type == "payment.failed":
        # Compensating contra-entry releasing reserved payable back to unreserved funding equity
        orig_auth_tx = await session.scalar(
            select(LedgerTransaction).where(
                LedgerTransaction.reference_id == str(pi.id),
                LedgerTransaction.transaction_type
                == LedgerTransactionType.MILESTONE_PAYMENT_AUTHORIZED.value,
            )
        )
        await post_balanced_journal_transaction(
            session,
            project=project,
            idempotency_key=f"ledger:failrev:{payload.provider_event_id}",
            transaction_type=LedgerTransactionType.PAYMENT_REVERSAL.value,
            reference_type="payment_instruction",
            reference_id=str(pi.id),
            currency_code=pi.currency_code,
            description=f"Contra-entry releasing payable on failed partner payout {payload.partner_reference}",
            lines=[
                JournalLineSpec(
                    account_type=FinancialAccountType.MILESTONE_PAYABLE_AUTHORIZED,
                    side=EntrySide.DEBIT,
                    amount=webhook_amt,
                ),
                JournalLineSpec(
                    account_type=FinancialAccountType.PROJECT_FUNDING_EQUITY,
                    side=EntrySide.CREDIT,
                    amount=webhook_amt,
                ),
            ],
            is_sandbox=pi.is_sandbox,
            posted_by_user_id=None,
            reverses_transaction_id=orig_auth_tx.id if orig_auth_tx else None,
        )
        pi.status = PaymentInstructionStatus.FAILED.value
        pi.failure_or_reversal_reason = "Partner webhook reported settlement failure."
        if ms is not None:
            ms.status = MilestoneStatus.INVESTOR_APPROVED.value

    await record_audit_event(
        session,
        action="payments.webhook_processed",
        resource_type="payment_instruction",
        resource_id=str(pi.id),
        new_values={
            "event_type": payload.event_type,
            "instruction_status": pi.status,
            "is_sandbox": pi.is_sandbox,
        },
        request=request,
    )
    await session.commit()
    return {"status": "processed", "instruction_status": pi.status}


@router.post(
    "/payments/instructions/{instruction_id}/reverse",
    response_model=PaymentInstructionDto,
    summary="Record a compensating Contra-Entry Refund or Reversal (Never mutates historical ledger rows)",
)
async def reverse_or_refund_payment_instruction(
    instruction_id: uuid.UUID,
    payload: ReversePaymentInstructionRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.FINANCE_OFFICER,
            SystemRole.COMPLIANCE_OFFICER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> PaymentInstructionDto:
    if not idempotency_key or len(idempotency_key.strip()) < 8:
        raise DPHAppException(
            code="IDEMPOTENCY_KEY_REQUIRED",
            message="Header 'Idempotency-Key' is mandatory for payment reversals.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    pi = await session.scalar(
        select(PaymentInstruction).where(PaymentInstruction.id == instruction_id)
    )
    if pi is None:
        raise DPHAppException(
            code="PAYMENT_INSTRUCTION_NOT_FOUND",
            message="Payment instruction not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if pi.status == PaymentInstructionStatus.REVERSED.value:
        return _serialize_instruction(pi)

    project = await load_project_with_relations(session, pi.project_id)
    amt = Decimal(pi.amount).quantize(MONEY_QUANT)

    if pi.status in {
        PaymentInstructionStatus.PAYMENT_AUTHORIZED.value,
        PaymentInstructionStatus.INSTRUCTION_SUBMITTED.value,
    }:
        orig_tx = await session.scalar(
            select(LedgerTransaction).where(
                LedgerTransaction.reference_id == str(pi.id),
                LedgerTransaction.transaction_type
                == LedgerTransactionType.MILESTONE_PAYMENT_AUTHORIZED.value,
            )
        )
        lines = [
            JournalLineSpec(
                account_type=FinancialAccountType.MILESTONE_PAYABLE_AUTHORIZED,
                side=EntrySide.DEBIT,
                amount=amt,
            ),
            JournalLineSpec(
                account_type=FinancialAccountType.PROJECT_FUNDING_EQUITY,
                side=EntrySide.CREDIT,
                amount=amt,
            ),
        ]
    elif pi.status == PaymentInstructionStatus.PAYMENT_CONFIRMED.value:
        orig_tx = await session.scalar(
            select(LedgerTransaction).where(
                LedgerTransaction.reference_id == str(pi.id),
                LedgerTransaction.transaction_type
                == LedgerTransactionType.PARTNER_DISBURSEMENT_SETTLED.value,
            )
        )
        lines = [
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
        ]
        budget = await session.scalar(
            select(ProjectBudget).where(ProjectBudget.project_id == project.id)
        )
        if budget is not None:
            budget.total_disbursed_amount = (
                Decimal(budget.total_disbursed_amount) - amt
            ).quantize(MONEY_QUANT)
    else:
        raise DPHAppException(
            code="REVERSAL_NOT_PERMITTED_FOR_STATUS",
            message=f"Cannot reverse payment instruction in status '{pi.status}'.",
            status_code=status.HTTP_409_CONFLICT,
        )

    await post_balanced_journal_transaction(
        session,
        project=project,
        idempotency_key=idempotency_key.strip(),
        transaction_type=LedgerTransactionType.PAYMENT_REVERSAL.value,
        reference_type="payment_instruction",
        reference_id=str(pi.id),
        currency_code=pi.currency_code,
        description=f"Compensating reversal of {pi.instruction_number}: {payload.reason.strip()}",
        lines=lines,
        is_sandbox=pi.is_sandbox,
        posted_by_user_id=principal.user.id,
        reverses_transaction_id=orig_tx.id if orig_tx else None,
    )

    pi.status = PaymentInstructionStatus.REVERSED.value
    pi.reversed_at = datetime.now(timezone.utc)
    pi.failure_or_reversal_reason = payload.reason.strip()

    await record_audit_event(
        session,
        action="payments.instruction_reversed",
        resource_type="payment_instruction",
        resource_id=str(pi.id),
        actor_user_id=principal.user.id,
        new_values={"status": pi.status, "reason": pi.failure_or_reversal_reason},
        request=request,
    )
    await session.commit()
    return _serialize_instruction(pi)


@router.post(
    "/admin/finance/reconciliations",
    response_model=ReconciliationDto,
    status_code=status.HTTP_201_CREATED,
    summary="Reconcile a confirmed Payment Instruction against Partner Bank Statement (Stage 8)",
)
async def reconcile_payment_instruction(
    payload: ReconcilePaymentInstructionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.FINANCE_OFFICER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> ReconciliationDto:
    try:
        pi_uuid = uuid.UUID(payload.payment_instruction_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_INSTRUCTION_ID",
            message="payment_instruction_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    pi = await session.scalar(select(PaymentInstruction).where(PaymentInstruction.id == pi_uuid))
    if pi is None:
        raise DPHAppException(
            code="PAYMENT_INSTRUCTION_NOT_FOUND",
            message="Payment instruction not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if pi.status != PaymentInstructionStatus.PAYMENT_CONFIRMED.value:
        raise DPHAppException(
            code="REQUIRES_CONFIRMED_PAYMENT",
            message=f"Only 'payment_confirmed' instructions can be reconciled (current: '{pi.status}').",
            status_code=status.HTTP_409_CONFLICT,
        )

    currency = payload.currency_code.upper()
    if currency != pi.currency_code:
        raise DPHAppException(
            code="CURRENCY_MISMATCH",
            message=f"Statement currency ({currency}) must match instruction currency ({pi.currency_code}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    stmt_amt = parse_positive_decimal_money(payload.statement_amount, "statement_amount")
    ledger_amt = Decimal(pi.amount).quantize(MONEY_QUANT)
    variance = (stmt_amt - ledger_amt).quantize(MONEY_QUANT)

    now = datetime.now(timezone.utc)
    if variance == Decimal("0.0000"):
        rec_status = ReconciliationStatus.MATCHED.value
        pi.status = PaymentInstructionStatus.RECONCILED.value
        pi.reconciled_at = now
    else:
        rec_status = ReconciliationStatus.EXCEPTION_FLAGGED.value

    rec = Reconciliation(
        project_id=pi.project_id,
        payment_instruction_id=pi.id,
        reconciled_by_user_id=principal.user.id,
        statement_reference=payload.statement_reference.strip(),
        statement_amount=stmt_amt,
        ledger_amount=ledger_amt,
        variance_amount=variance,
        currency_code=currency,
        status=rec_status,
        notes=payload.notes.strip(),
        is_sandbox=pi.is_sandbox,
        reconciled_at=now,
    )
    session.add(rec)
    await session.flush()

    await record_audit_event(
        session,
        action="finance.reconciliation_recorded",
        resource_type="reconciliation",
        resource_id=str(rec.id),
        actor_user_id=principal.user.id,
        new_values={
            "status": rec_status,
            "variance_amount": format_decimal_4(variance),
        },
        request=request,
    )
    await session.commit()

    return ReconciliationDto(
        reconciliation_id=str(rec.id),
        project_id=str(rec.project_id),
        payment_instruction_id=str(rec.payment_instruction_id),
        statement_reference=rec.statement_reference,
        statement_amount=format_decimal_4(rec.statement_amount),
        ledger_amount=format_decimal_4(rec.ledger_amount),
        variance_amount=format_decimal_4(rec.variance_amount),
        currency_code=rec.currency_code,
        status=rec.status,
        notes=rec.notes,
        is_sandbox=rec.is_sandbox,
        reconciled_at=now.isoformat(),
    )


@router.get(
    "/admin/finance/reconciliations",
    response_model=list[ReconciliationDto],
    summary="List financial reconciliations and flagged variance exceptions",
)
async def list_reconciliations(
    _principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.FINANCE_OFFICER,
            SystemRole.COMPLIANCE_OFFICER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> list[ReconciliationDto]:
    items = (
        await session.scalars(select(Reconciliation).order_by(Reconciliation.reconciled_at.desc()))
    ).all()
    return [
        ReconciliationDto(
            reconciliation_id=str(r.id),
            project_id=str(r.project_id),
            payment_instruction_id=str(r.payment_instruction_id),
            statement_reference=r.statement_reference,
            statement_amount=format_decimal_4(r.statement_amount),
            ledger_amount=format_decimal_4(r.ledger_amount),
            variance_amount=format_decimal_4(r.variance_amount),
            currency_code=r.currency_code,
            status=r.status,
            notes=r.notes,
            is_sandbox=r.is_sandbox,
            reconciled_at=r.reconciled_at.isoformat(),
        )
        for r in items
    ]
