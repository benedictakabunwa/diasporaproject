"""Phase 8 QA Suite: OWASP Security, RBAC, Input Validation, Financial Edge Cases, and Real-Data Analytics."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.roles import SystemRole
from tests.test_phase6_communication_and_disputes import (
    _seed_staff,
    phase6_client,  # noqa: F401
)


@pytest.mark.asyncio
async def test_owasp_headers_auth_gates_and_sqli_resilience(
    phase6_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = phase6_client

    # 1. Mandatory OWASP security headers & correlation ID on every response
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Cache-Control"] == "no-store"
    assert health.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert health.headers["X-Request-ID"].startswith("req_")

    # 2. Live payments killswitch must remain locked in dev/test
    settings = get_settings()
    assert settings.LIVE_PAYMENTS_ENABLED is False
    assert settings.PAYMENT_PROVIDER_MODE == "sandbox"

    # 3. Unauthenticated access strictly rejected across protected endpoints
    for path in (
        "/api/v1/users/me",
        "/api/v1/projects",
        "/api/v1/admin/finance/report",
        "/api/v1/analytics/admin/dashboard",
        "/api/v1/analytics/investor/dashboard",
    ):
        res = await client.get(path)
        assert res.status_code == 401

    # 4. SQLi / malformed path parameter payloads fail cleanly (422, never 500 or stack trace)
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "qa.investor@dph.example",
            "password": "QaInvPassword!2026",
            "first_name": "Ada",
            "last_name": "Obi",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    tok = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "qa.investor@dph.example", "password": "QaInvPassword!2026"},
        )
    ).json()["access_token"]
    inv_headers = {"Authorization": f"Bearer {tok}"}

    sqli = await client.get(
        "/api/v1/projects/00000000-0000-0000-0000-000000000000' OR '1'='1",
        headers=inv_headers,
    )
    assert sqli.status_code == 422
    assert "traceback" not in sqli.text.lower()


@pytest.mark.asyncio
async def test_financial_edge_cases_webhook_tampering_and_real_analytics(
    phase6_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase6_client

    await _seed_staff(session_factory, "ops.qa@dph.example", "OpsPass!202612", SystemRole.OPERATIONS_MANAGER)
    ops_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ops.qa@dph.example', 'password': 'OpsPass!202612'})).json()['access_token']}"
    }

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "fin.qa@dph.example",
            "password": "FinQaPassword!2026",
            "first_name": "Yusuf",
            "last_name": "Danladi",
            "country_of_residence_iso": "US",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'fin.qa@dph.example', 'password': 'FinQaPassword!2026'})).json()['access_token']}"
    }

    pr = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "residential_construction",
            "country_iso": "NG",
            "state_code": "LA",
            "city_or_locality": "Victoria Island",
            "title": "Abuja QA Villa",
            "scope_summary": "Financial edge case and analytics verification.",
            "estimated_budget_amount": "30000000.0000",
            "currency_code": "NGN",
        },
    )
    conv = await client.post(
        f"/api/v1/admin/project-requests/{pr.json()['id']}/review",
        headers=ops_headers,
        json={"decision": "approve_and_open_project", "review_notes": "Approved."},
    )
    project_id = conv.json()["converted_project_id"]

    # 1. Reject negative or zero funding amounts
    neg_fund = await client.post(
        f"/api/v1/projects/{project_id}/finance/partner-funding",
        headers={**inv_headers, "Idempotency-Key": str(uuid.uuid4())},
        json={
            "amount": "-500.0000",
            "currency_code": "NGN",
            "partner_deposit_reference": "SBX-NEG-1",
        },
    )
    assert neg_fund.status_code in {400, 422}

    # 2. Reject cross-currency ledger mixing (USD into NGN project)
    fx_mix = await client.post(
        f"/api/v1/projects/{project_id}/finance/partner-funding",
        headers={**inv_headers, "Idempotency-Key": str(uuid.uuid4())},
        json={
            "amount": "1000.0000",
            "currency_code": "USD",
            "partner_deposit_reference": "SBX-MIX-1",
        },
    )
    assert fx_mix.status_code in {400, 409, 422}

    # 3. Reject tampered financial partner webhook signature
    tampered_webhook = await client.post(
        "/api/v1/payments/webhooks/partner",
        headers={"X-DPH-Partner-Signature": "sha256=0000deadbeef"},
        json={
            "event_id": "evt_tamper_1",
            "partner_reference": "SBX-REF-NONE",
            "status": "settled",
            "amount": "1000.0000",
            "currency_code": "NGN",
        },
    )
    assert tampered_webhook.status_code == 401
    assert tampered_webhook.json()["error"]["code"] == "INVALID_WEBHOOK_SIGNATURE"

    # 4. Real-data Analytics verification + RBAC enforcement
    inv_stats = await client.get("/api/v1/analytics/investor/dashboard", headers=inv_headers)
    assert inv_stats.status_code == 200
    assert inv_stats.json()["is_real_data"] is True

    # Investor blocked from Admin analytics
    admin_forbidden = await client.get("/api/v1/analytics/admin/dashboard", headers=inv_headers)
    assert admin_forbidden.status_code == 403

    # Operations staff accesses real Admin analytics
    admin_stats = await client.get("/api/v1/analytics/admin/dashboard", headers=ops_headers)
    assert admin_stats.status_code == 200
    assert admin_stats.json()["is_real_data"] is True
    assert admin_stats.json()["total_active_users"] >= 2
