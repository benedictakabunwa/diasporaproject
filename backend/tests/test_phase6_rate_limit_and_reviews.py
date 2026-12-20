"""Phase 6 close-out integration tests: API rate limiting, project completion, and reviews."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.middleware import reset_rate_limiter
from app.core.roles import SystemRole
from tests.test_phase6_communication_and_disputes import (
    _register_verified_pro,
    _seed_staff,
    phase6_client,  # noqa: F401
)


@pytest.mark.asyncio
async def test_api_rate_limiting_enforces_429_and_exempts_health(
    phase6_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = phase6_client
    reset_rate_limiter()
    settings = get_settings()
    orig_limit = settings.RATE_LIMIT_AUTH_PER_MINUTE
    settings.RATE_LIMIT_AUTH_PER_MINUTE = 3
    try:
        for _ in range(3):
            res = await client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "wrongpassword123"},
            )
            assert res.status_code != 429

        blocked = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "wrongpassword123"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in blocked.headers

        health = await client.get("/api/v1/health")
        assert health.status_code == 200
    finally:
        settings.RATE_LIMIT_AUTH_PER_MINUTE = orig_limit
        reset_rate_limiter()


@pytest.mark.asyncio
async def test_project_completion_and_verified_professional_reviews(
    phase6_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase6_client
    reset_rate_limiter()

    await _seed_staff(session_factory, "ops.rev@dph.example", "OpsPass!202612", SystemRole.OPERATIONS_MANAGER)
    await _seed_staff(session_factory, "ver.rev@dph.example", "VerPass!202612", SystemRole.VERIFICATION_OFFICER)

    ops_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ops.rev@dph.example', 'password': 'OpsPass!202612'})).json()['access_token']}"
    }
    ver_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ver.rev@dph.example', 'password': 'VerPass!202612'})).json()['access_token']}"
    }

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor.rev@dph.example",
            "password": "InvRevPassword!2026",
            "first_name": "Chidi",
            "last_name": "Okafor",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'investor.rev@dph.example', 'password': 'InvRevPassword!2026'})).json()['access_token']}"
    }

    pro_uid, pro_headers = await _register_verified_pro(
        client, ver_headers, "architect.rev@dph.example", ["architect"], "ARCON", "ARC-9910"
    )

    pr = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "residential_construction",
            "country_iso": "NG",
            "state_code": "LA",
            "city_or_locality": "Lekki Phase 1",
            "title": "Completed Duplex Handover & Review Test",
            "scope_summary": "Testing handover completion and post-completion verified review.",
            "estimated_budget_amount": "50000000.0000",
            "currency_code": "NGN",
        },
    )
    assert pr.status_code == 201
    conv = await client.post(
        f"/api/v1/admin/project-requests/{pr.json()['id']}/review",
        headers=ops_headers,
        json={"decision": "approve_and_open_project", "review_notes": "Approved."},
    )
    project_id = conv.json()["converted_project_id"]

    assign = await client.post(
        f"/api/v1/projects/{project_id}/assignments",
        headers=inv_headers,
        json={
            "professional_user_id": pro_uid,
            "assigned_role": "architect",
            "scope_of_responsibility": "Lead Architect",
        },
    )
    assert assign.status_code == 201
    member_id = assign.json()["member_id"]
    accept = await client.post(
        f"/api/v1/projects/{project_id}/assignments/{member_id}/respond",
        headers=pro_headers,
        json={"decision": "accepted"},
    )
    assert accept.status_code == 200

    # 1. Cannot review before project completion
    pre_review = await client.post(
        f"/api/v1/projects/{project_id}/reviews",
        headers=inv_headers,
        json={
            "professional_user_id": pro_uid,
            "rating": 5,
            "headline": "Too early",
            "comment": "Attempting to review before project completion.",
        },
    )
    assert pre_review.status_code == 409
    assert pre_review.json()["error"]["code"] == "PROJECT_NOT_COMPLETED"

    # 2. Complete project handover
    complete_res = await client.post(
        f"/api/v1/projects/{project_id}/complete",
        headers=inv_headers,
        json={"handover_notes": "Final inspection passed and keys handed over cleanly."},
    )
    assert complete_res.status_code == 200
    assert complete_res.json()["status"] == "completed"

    # 3. Professional cannot review themselves
    pro_self_review = await client.post(
        f"/api/v1/projects/{project_id}/reviews",
        headers=pro_headers,
        json={
            "professional_user_id": pro_uid,
            "rating": 5,
            "headline": "Self review attempt",
            "comment": "Should be rejected by backend RBAC.",
        },
    )
    assert pro_self_review.status_code == 403

    # 4. Investor submits verified 5-star review
    ok_review = await client.post(
        f"/api/v1/projects/{project_id}/reviews",
        headers=inv_headers,
        json={
            "professional_user_id": pro_uid,
            "rating": 5,
            "headline": "Transparent reporting and on-schedule delivery",
            "comment": "Every milestone drawing and site update was delivered on time.",
        },
    )
    assert ok_review.status_code == 201
    assert ok_review.json()["rating"] == 5

    # 5. Duplicate review blocked
    dup_review = await client.post(
        f"/api/v1/projects/{project_id}/reviews",
        headers=inv_headers,
        json={
            "professional_user_id": pro_uid,
            "rating": 4,
            "headline": "Duplicate",
            "comment": "Cannot submit two reviews for the same professional on one project.",
        },
    )
    assert dup_review.status_code == 409

    # 6. Professional aggregate rating reflects real DB review
    summary = await client.get(
        f"/api/v1/professionals/{pro_uid}/reviews",
        headers=inv_headers,
    )
    assert summary.status_code == 200
    assert summary.json()["total_reviews"] == 1
    assert summary.json()["average_rating"] == 5.0
