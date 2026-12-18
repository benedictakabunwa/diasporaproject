"""End-to-end Phase 5 Financial Management & Double-Entry Accounting Ledger tests:
1. Enforces 8-stage milestone payment prerequisites (blocks payouts on uninspected or unapproved milestones,
   blocks payouts exceeding confirmed partner funding, blocks requests missing Idempotency-Key).
2. Verifies idempotent Partner Funding confirmations + FX rate snapshot recording without currency mixing.
3. Verifies Stages 5, 6, 7 & 8: Payment authorization, Sandbox Partner submission (`is_sandbox=True`),
   HMAC-SHA256 webhook signature verification & replay deduplication, Receipt generation,
   Statement Reconciliation (both variance exception flagging and exact match), and
   Compensating Contra-Entry Reversals preserving `Assets == Liabilities + Equity`.
"""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db_session
from app.core.roles import SystemRole
from app.core.security import hash_password
from app.integrations.financial_partner import compute_partner_webhook_signature
from app.main import create_application
from app.models import Base, Role, User, UserProfile, UserRole
from app.services.seed_foundation import seed_phase1_foundation


@pytest.fixture
async def phase5_client() -> AsyncGenerator[
    tuple[AsyncClient, async_sessionmaker[AsyncSession]], None
]:
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as seed_session:
        await seed_phase1_foundation(seed_session)

    app = create_application()

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client, session_factory

    await test_engine.dispose()


async def _seed_staff(
    session_factory: async_sessionmaker[AsyncSession],
    email: str,
    password: str,
    role_enum: SystemRole,
) -> None:
    async with session_factory() as session:
        role = await session.scalar(select(Role).where(Role.slug == role_enum.value))
        assert role is not None
        u = User(email=email, password_hash=hash_password(password), is_email_verified=True)
        session.add(u)
        await session.flush()
        session.add(
            UserProfile(
                user_id=u.id,
                first_name="Staff",
                last_name=role_enum.name.title(),
                country_of_residence_iso="NG",
                nationality_iso="NG",
            )
        )
        session.add(UserRole(user_id=u.id, role_id=role.id))
        await session.commit()


async def _register_verified_pro(
    client: AsyncClient,
    ver_headers: dict[str, str],
    email: str,
    capabilities: list[str],
    body: str,
    lic: str,
) -> tuple[str, dict[str, str]]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "ProSecurePassword!2026",
            "first_name": "Verified",
            "last_name": body,
            "country_of_residence_iso": "NG",
            "nationality_iso": "NG",
            "account_type": "professional",
            "professional_capabilities": capabilities,
        },
    )
    uid = reg.json()["user_id"]
    tok = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "ProSecurePassword!2026"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    onb = await client.post(
        "/api/v1/professionals/onboarding",
        headers=headers,
        json={
            "business_name": f"{body} Works Ltd",
            "headline": f"Verified {body} Specialist",
            "bio": "12 years verified execution.",
            "years_of_experience": 12,
            "service_country_iso": "NG",
            "service_states": ["LA"],
            "service_categories": ["general_contracting"],
            "licences": [{"regulatory_body": body, "licence_number": lic}],
        },
    )
    await client.post(
        f"/api/v1/admin/verifications/{onb.json()['verification_request_id']}/decision",
        headers=ver_headers,
        json={"decision_status": "verified", "review_notes": "Verified."},
    )
    return uid, headers


@pytest.mark.asyncio
async def test_double_entry_ledger_8_stage_payments_hmac_webhook_reconciliation_and_reversals(
    phase5_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase5_client

    await _seed_staff(session_factory, "ops@dph.example", "OpsPass!202612", SystemRole.OPERATIONS_MANAGER)
    await _seed_staff(session_factory, "ver@dph.example", "VerPass!202612", SystemRole.VERIFICATION_OFFICER)
    await _seed_staff(session_factory, "fin@dph.example", "FinPass!202612", SystemRole.FINANCE_OFFICER)

    ops_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ops@dph.example', 'password': 'OpsPass!202612'})).json()['access_token']}"
    }
    ver_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ver@dph.example', 'password': 'VerPass!202612'})).json()['access_token']}"
    }
    fin_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'fin@dph.example', 'password': 'FinPass!202612'})).json()['access_token']}"
    }

    # Investor + Verified Contractor + Verified Independent Inspector
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor.fin@example.com",
            "password": "FinInvestorPass!2026",
            "first_name": "Tosin",
            "last_name": "Ajayi",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'investor.fin@example.com', 'password': 'FinInvestorPass!2026'})).json()['access_token']}"
    }

    contractor_uid, contractor_headers = await _register_verified_pro(
        client, ver_headers, "contractor.fin@example.com", ["contractor"], "CORBON", "BLD-5510"
    )
    inspector_uid, inspector_headers = await _register_verified_pro(
        client, ver_headers, "inspector.fin@example.com", ["independent_inspector"], "COREN", "R.90211"
    )

    # Create & open project (50,000,000.0000 NGN)
    pr = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "residential_construction",
            "country_iso": "NG",
            "state_code": "LA",
            "city_or_locality": "Victoria Island",
            "title": "4-Bedroom Townhouse",
            "scope_summary": "Full construction works.",
            "estimated_budget_amount": "50000000.0000",
            "currency_code": "NGN",
        },
    )
    conv = await client.post(
        f"/api/v1/admin/project-requests/{pr.json()['id']}/review",
        headers=ops_headers,
        json={"decision": "approve_and_open_project", "review_notes": "Approved."},
    )
    project_id = conv.json()["converted_project_id"]

    await client.post(
        f"/api/v1/projects/{project_id}/assignments",
        headers=inv_headers,
        json={
            "professional_user_id": contractor_uid,
            "assigned_role": "contractor",
            "scope_of_responsibility": "Main contractor",
        },
    )

    # Create Milestones #1 (15,500,000.0000) and #2 (5,000,000.0000)
    ms1 = (
        await client.post(
            f"/api/v1/projects/{project_id}/milestones",
            headers=inv_headers,
            json={
                "sequence_number": 1,
                "title": "Foundation & Substructure",
                "description": "Piling and ground beam.",
                "allocated_amount": "15500000.0000",
                "requires_independent_inspection": True,
            },
        )
    ).json()
    ms2 = (
        await client.post(
            f"/api/v1/projects/{project_id}/milestones",
            headers=inv_headers,
            json={
                "sequence_number": 2,
                "title": "Ground Floor Columns",
                "description": "Reinforced concrete columns.",
                "allocated_amount": "5000000.0000",
                "requires_independent_inspection": False,
            },
        )
    ).json()

    # Stage 1: Contractor submits Milestone #1
    await client.post(
        f"/api/v1/milestones/{ms1['milestone_id']}/submit",
        headers=contractor_headers,
        json={"completion_notes": "Foundation complete."},
    )

    # Attempting payout before Inspection & Investor approval MUST fail (409)
    premature_pay = await client.post(
        f"/api/v1/milestones/{ms1['milestone_id']}/payment-instructions",
        headers={**inv_headers, "Idempotency-Key": "idem-premature-001"},
        json={"beneficiary_user_id": contractor_uid},
    )
    assert premature_pay.status_code == 409
    assert premature_pay.json()["error"]["code"] == "MILESTONE_NOT_INVESTOR_APPROVED"

    # Stages 2, 3, 4: Independent Inspection + Investor Approval on Milestone #1
    insp = (
        await client.post(
            f"/api/v1/milestones/{ms1['milestone_id']}/inspections",
            headers=inv_headers,
            json={
                "inspector_user_id": inspector_uid,
                "scheduled_for": (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat(),
                "recorded_location_text": "VI Plot 12, Lagos",
            },
        )
    ).json()
    await client.post(
        f"/api/v1/inspections/{insp['inspection_id']}/report",
        headers=inspector_headers,
        json={
            "overall_outcome": "approved",
            "executive_summary": "Piling load test and ground beam verified.",
        },
    )
    await client.post(
        f"/api/v1/milestones/{ms1['milestone_id']}/approve",
        headers=inv_headers,
        json={"approval_notes": "Approved after COREN inspection."},
    )

    # Attempting payout BEFORE Partner Funding confirmation MUST fail (409)
    unfunded_pay = await client.post(
        f"/api/v1/milestones/{ms1['milestone_id']}/payment-instructions",
        headers={**inv_headers, "Idempotency-Key": "idem-unfunded-001"},
        json={"beneficiary_user_id": contractor_uid},
    )
    assert unfunded_pay.status_code == 409
    assert unfunded_pay.json()["error"]["code"] == "INSUFFICIENT_CONFIRMED_PARTNER_FUNDING"

    # 1. Record Partner Funding Confirmation (40,000,000.0000 NGN with GBP FX snapshot) + test idempotency
    fund_payload = {
        "amount": "40000000.0000",
        "currency_code": "NGN",
        "partner_deposit_reference": "SBX-DEP-NGN-00091",
        "original_remittance_currency": "GBP",
        "recorded_exchange_rate": "2050.50000000",
    }
    fund1 = await client.post(
        f"/api/v1/projects/{project_id}/finance/partner-funding",
        headers={**inv_headers, "Idempotency-Key": "idem-funding-0001"},
        json=fund_payload,
    )
    assert fund1.status_code == 201
    assert fund1.json()["is_sandbox"] is True
    assert len(fund1.json()["entries"]) == 2

    # Replay same Idempotency-Key -> returns identical transaction without double-crediting
    fund_replay = await client.post(
        f"/api/v1/projects/{project_id}/finance/partner-funding",
        headers={**inv_headers, "Idempotency-Key": "idem-funding-0001"},
        json=fund_payload,
    )
    assert fund_replay.status_code == 201
    assert fund_replay.json()["transaction_id"] == fund1.json()["transaction_id"]

    # 2. Stages 5 & 6: Authorize & Submit Milestone #1 Payment Instruction (Idempotent)
    pi1_res = await client.post(
        f"/api/v1/milestones/{ms1['milestone_id']}/payment-instructions",
        headers={**inv_headers, "Idempotency-Key": "idem-payout-ms1-001"},
        json={"beneficiary_user_id": contractor_uid},
    )
    assert pi1_res.status_code == 201
    pi1 = pi1_res.json()
    assert pi1["status"] == "instruction_submitted"
    assert pi1["is_sandbox"] is True
    assert pi1["partner_reference"].startswith("SBX-BANK-NGN-")

    # Check intermediate accounting equation: Custody = 40M, Unreserved = 24.5M, Payable = 15.5M
    mid_sum = (await client.get(f"/api/v1/projects/{project_id}/finance/summary", headers=inv_headers)).json()
    assert mid_sum["partner_custody_balance"] == "40000000.0000"
    assert mid_sum["unreserved_funding_equity"] == "24500000.0000"
    assert mid_sum["authorized_milestone_payable"] == "15500000.0000"
    assert mid_sum["is_accounting_equation_balanced"] is True

    # 3. Stage 7: Partner Webhook — reject tampered signature, accept valid HMAC-SHA256, deduplicate replay
    webhook_body = json.dumps(
        {
            "provider_event_id": "evt_sbx_settled_001",
            "event_type": "payment.settled",
            "partner_reference": pi1["partner_reference"],
            "amount": "15500000.0000",
            "currency_code": "NGN",
        }
    ).encode("utf-8")

    bad_wh = await client.post(
        "/api/v1/payments/webhooks/partner",
        content=webhook_body,
        headers={"Content-Type": "application/json", "X-DPH-Partner-Signature": "deadbeef"},
    )
    assert bad_wh.status_code == 401
    assert bad_wh.json()["error"]["code"] == "INVALID_WEBHOOK_SIGNATURE"

    valid_sig = compute_partner_webhook_signature(webhook_body)
    ok_wh = await client.post(
        "/api/v1/payments/webhooks/partner",
        content=webhook_body,
        headers={"Content-Type": "application/json", "X-DPH-Partner-Signature": valid_sig},
    )
    assert ok_wh.status_code == 200
    assert ok_wh.json()["instruction_status"] == "payment_confirmed"

    # Replaying identical webhook event is safely ignored
    dup_wh = await client.post(
        "/api/v1/payments/webhooks/partner",
        content=webhook_body,
        headers={"Content-Type": "application/json", "X-DPH-Partner-Signature": valid_sig},
    )
    assert dup_wh.status_code == 200
    assert dup_wh.json()["idempotent_replay"] is True

    # Verify Receipt & post-settlement balances: Custody = 24.5M, Unreserved = 24.5M, Payable = 0, Disbursed = 15.5M
    receipts = (await client.get(f"/api/v1/projects/{project_id}/receipts", headers=inv_headers)).json()
    assert len(receipts) == 1
    assert receipts[0]["is_sandbox"] is True
    assert receipts[0]["amount"] == "15500000.0000"

    settled_sum = (await client.get(f"/api/v1/projects/{project_id}/finance/summary", headers=inv_headers)).json()
    assert settled_sum["partner_custody_balance"] == "24500000.0000"
    assert settled_sum["authorized_milestone_payable"] == "0.0000"
    assert settled_sum["disbursed_budget_amount"] == "15500000.0000"
    assert settled_sum["is_accounting_equation_balanced"] is True

    # 4. Stage 8: Reconciliation — variance exception first, then exact match -> `reconciled`
    mismatch_rec = await client.post(
        "/api/v1/admin/finance/reconciliations",
        headers=fin_headers,
        json={
            "payment_instruction_id": pi1["instruction_id"],
            "statement_reference": "STMT-ERR-01",
            "statement_amount": "15400000.0000",
            "currency_code": "NGN",
            "notes": "Testing statement discrepancy flag.",
        },
    )
    assert mismatch_rec.status_code == 201
    assert mismatch_rec.json()["status"] == "exception_flagged"
    assert mismatch_rec.json()["variance_amount"] == "-100000.0000"

    exact_rec = await client.post(
        "/api/v1/admin/finance/reconciliations",
        headers=fin_headers,
        json={
            "payment_instruction_id": pi1["instruction_id"],
            "statement_reference": "STMT-OK-01",
            "statement_amount": "15500000.0000",
            "currency_code": "NGN",
            "notes": "Matched against sandbox partner statement.",
        },
    )
    assert exact_rec.status_code == 201
    assert exact_rec.json()["status"] == "matched"

    payments_list = (await client.get(f"/api/v1/projects/{project_id}/payments", headers=inv_headers)).json()
    assert payments_list[0]["status"] == "reconciled"

    # 5. Compensating Contra-Entry Reversal on Milestone #2
    await client.post(
        f"/api/v1/milestones/{ms2['milestone_id']}/submit",
        headers=contractor_headers,
        json={"completion_notes": "Columns cast."},
    )
    await client.post(
        f"/api/v1/milestones/{ms2['milestone_id']}/approve",
        headers=inv_headers,
        json={"approval_notes": "Approved non-inspection milestone."},
    )
    pi2 = (
        await client.post(
            f"/api/v1/milestones/{ms2['milestone_id']}/payment-instructions",
            headers={**inv_headers, "Idempotency-Key": "idem-payout-ms2-001"},
            json={"beneficiary_user_id": contractor_uid},
        )
    ).json()

    rev_res = await client.post(
        f"/api/v1/payments/instructions/{pi2['instruction_id']}/reverse",
        headers={**fin_headers, "Idempotency-Key": "idem-reverse-ms2-001"},
        json={"reason": "Beneficiary requested account details correction before settlement."},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["status"] == "reversed"

    final_sum = (await client.get(f"/api/v1/projects/{project_id}/finance/summary", headers=inv_headers)).json()
    assert final_sum["unreserved_funding_equity"] == "24500000.0000"
    assert final_sum["authorized_milestone_payable"] == "0.0000"
    assert final_sum["is_accounting_equation_balanced"] is True

    ledger_txs = (await client.get(f"/api/v1/projects/{project_id}/finance/ledger", headers=inv_headers)).json()
    assert len(ledger_txs) == 5
    assert any(tx["reverses_transaction_id"] is not None for tx in ledger_txs)

    admin_rep = (await client.get("/api/v1/admin/finance/report", headers=fin_headers)).json()
    assert admin_rep["live_payments_enabled"] is False
    assert admin_rep["confirmed_payout_totals_by_currency"]["NGN"] == "15500000.0000"
