"""Phase 7 AI Advisory Assistant tests:
1. Deterministic stub self-identification (`is_stub=True`, `advisory_only=True`, `requires_human_review=True`).
2. Project request classification, progress summary + delay risk indicators, and exact Decimal cost variance flags.
3. Private Vault document extraction & quarantine block (`403 DOCUMENT_QUARANTINED_OR_UNSCANNED`).
4. BOLA isolation for uninvolved users.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.roles import SystemRole
from app.models import ProjectMilestone
from tests.test_phase6_communication_and_disputes import (
    _register_verified_pro,
    _seed_staff,
    phase6_client,  # noqa: F401
)


@pytest.mark.asyncio
async def test_ai_advisory_features_and_guardrails(
    phase6_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase6_client

    await _seed_staff(session_factory, "ops.ai@dph.example", "OpsPass!202612", SystemRole.OPERATIONS_MANAGER)
    await _seed_staff(session_factory, "ver.ai@dph.example", "VerPass!202612", SystemRole.VERIFICATION_OFFICER)

    ops_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ops.ai@dph.example', 'password': 'OpsPass!202612'})).json()['access_token']}"
    }
    ver_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ver.ai@dph.example', 'password': 'VerPass!202612'})).json()['access_token']}"
    }

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor.ai@dph.example",
            "password": "InvAiPassword!2026",
            "first_name": "Ngozi",
            "last_name": "Eze",
            "country_of_residence_iso": "US",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'investor.ai@dph.example', 'password': 'InvAiPassword!2026'})).json()['access_token']}"
    }

    # Outsider user for BOLA test
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "outsider.ai@dph.example",
            "password": "OutAiPassword!2026",
            "first_name": "Tunde",
            "last_name": "Balogun",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    outsider_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'outsider.ai@dph.example', 'password': 'OutAiPassword!2026'})).json()['access_token']}"
    }

    # 1. Request classification (land title vs construction)
    cls_res = await client.post(
        "/api/v1/ai/requests/classify",
        headers=inv_headers,
        json={
            "title": "Verify 2-plot C of O land title in Ajah",
            "description": "Need a property lawyer and land surveyor to verify boundary beacons and title deed.",
        },
    )
    assert cls_res.status_code == 200
    cls_body = cls_res.json()
    assert cls_body["is_stub"] is True
    assert cls_body["advisory_only"] is True
    assert cls_body["requires_human_review"] is True
    assert cls_body["suggested_category_slug"] == "land_property_acquisition"
    assert "Does not certify land ownership" in cls_body["guardrail_disclaimer"]

    # 2. Create project, submit a >15% over-budget proposal, and add an overdue milestone
    pr = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "residential_construction",
            "country_iso": "NG",
            "state_code": "LA",
            "city_or_locality": "Lekki",
            "title": "4-Bedroom Duplex AI Check",
            "scope_summary": "Residential construction with BOQ and cost monitoring.",
            "estimated_budget_amount": "40000000.0000",
            "currency_code": "NGN",
        },
    )
    conv = await client.post(
        f"/api/v1/admin/project-requests/{pr.json()['id']}/review",
        headers=ops_headers,
        json={"decision": "approve_and_open_project", "review_notes": "Approved."},
    )
    project_id = conv.json()["converted_project_id"]

    _, pro_headers = await _register_verified_pro(
        client, ver_headers, "qs.ai@dph.example", ["quantity_surveyor"], "NIQS", "QS-7712"
    )
    prop = await client.post(
        f"/api/v1/projects/{project_id}/proposals",
        headers=pro_headers,
        json={
            "proposed_role": "quantity_surveyor",
            "executive_summary": "Full substructure and superstructure works.",
            "approach_and_deliverables": "Itemized BOQ, cost control, and bi-weekly site valuations.",
            "estimated_duration_days": 180,
            "currency_code": "NGN",
            "line_items": [
                {
                    "description": "Main structural build",
                    "unit": "lot",
                    "quantity": "1.0000",
                    "unit_price": "52000000.0000",
                }
            ],
        },
    )
    assert prop.status_code == 201
    proposal_id = prop.json()["proposal_id"]

    # Seed an overdue milestone
    async with session_factory() as session:
        session.add(
            ProjectMilestone(
                project_id=__import__("uuid").UUID(project_id),
                sequence_number=1,
                title="Substructure Foundation",
                description="Excavation and raft slab",
                allocated_amount=__import__("decimal").Decimal("12000000.0000"),
                currency_code="NGN",
                scheduled_due_date=date.today() - timedelta(days=5),
                status="in_progress",
            )
        )
        await session.commit()

    # 3. Cost variation analysis flags >15% variance (52M vs 40M = +30.00%)
    cost_res = await client.post(
        f"/api/v1/ai/projects/{project_id}/cost-analysis",
        headers=inv_headers,
    )
    assert cost_res.status_code == 200
    cost_body = cost_res.json()
    assert cost_body["is_stub"] is True
    assert cost_body["advisory_only"] is True
    assert cost_body["variance_percentage"] == "30.00"
    assert any(">15% threshold" in a for a in cost_body["anomalies"])

    # 4. Progress summary detects overdue milestone risk
    prog_res = await client.post(
        f"/api/v1/ai/projects/{project_id}/progress-summary",
        headers=inv_headers,
    )
    assert prog_res.status_code == 200
    prog_body = prog_res.json()
    assert prog_body["delay_risk_level"] == "watch"
    assert any("Substructure Foundation" in r for r in prog_body["risk_indicators"])

    # 5. Proposal plain-language explainer
    exp_res = await client.post(
        f"/api/v1/ai/projects/{project_id}/proposals/{proposal_id}/explain",
        headers=inv_headers,
    )
    assert exp_res.status_code == 200
    assert "52000000.0000 NGN" in exp_res.json()["plain_language_summary"]

    # 6. Document extraction (clean succeeds, quarantined blocked with 403)
    clean_doc = await client.post(
        "/api/v1/documents",
        headers=inv_headers,
        json={
            "project_id": project_id,
            "category": "bill_of_quantities",
            "title": "Draft BOQ Sheet",
            "original_filename": "draft-boq.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 40960,
            "sha256_checksum": "b" * 64,
            "access_scope": "project_members",
        },
    )
    assert clean_doc.status_code == 201
    clean_doc_id = clean_doc.json()["document_id"]
    ext_ok = await client.post(
        f"/api/v1/ai/projects/{project_id}/documents/{clean_doc_id}/extract",
        headers=inv_headers,
    )
    assert ext_ok.status_code == 200
    assert ext_ok.json()["extracted_fields"]["detected_category"] == "bill_of_quantities"

    bad_doc = await client.post(
        "/api/v1/documents",
        headers=inv_headers,
        json={
            "project_id": project_id,
            "category": "project_photograph",
            "title": "Suspect File",
            "original_filename": "eicar_test_payload.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 1024,
            "sha256_checksum": "c" * 64,
            "access_scope": "project_members",
        },
    )
    assert bad_doc.status_code == 201
    bad_doc_id = bad_doc.json()["document_id"]
    ext_blocked = await client.post(
        f"/api/v1/ai/projects/{project_id}/documents/{bad_doc_id}/extract",
        headers=inv_headers,
    )
    assert ext_blocked.status_code == 403

    # 7. BOLA isolation
    bola = await client.post(
        f"/api/v1/ai/projects/{project_id}/progress-summary",
        headers=outsider_headers,
    )
    assert bola.status_code == 403
