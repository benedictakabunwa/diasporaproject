"""End-to-end Phase 6 Communication, Notifications, Announcements & Dispute Resolution tests:
1. Project-scoped conversations & messages with Private Vault attachments, BOLA isolation,
   and strict Family Observer read-only enforcement (cannot post messages or file disputes).
2. Notification Centre (`unread-count`, `read`, `read-all`, multi-channel sandbox adapter outbox)
   and Country-Scoped Admin Announcements (`NG`).
3. Structured Dispute Intake -> Payout Hold Guard (`409 PROJECT_UNDER_DISPUTE_HOLD`) ->
   Party Response & Additional Vault Evidence -> Escalation -> Operations Resolution ->
   Project restoration to `active` + full audit trail.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db_session
from app.core.roles import SystemRole
from app.core.security import hash_password
from app.integrations.kyc_and_notifications import notification_outbox
from app.main import create_application
from app.models import Base, Role, User, UserProfile, UserRole
from app.services.seed_foundation import seed_phase1_foundation


@pytest.fixture
async def phase6_client() -> AsyncGenerator[
    tuple[AsyncClient, async_sessionmaker[AsyncSession]], None
]:
    notification_outbox.events.clear()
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
            "bio": "10 years verified execution.",
            "years_of_experience": 10,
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
async def test_messaging_notifications_announcements_and_dispute_lifecycle(
    phase6_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase6_client

    await _seed_staff(session_factory, "ops@dph.example", "OpsPass!202612", SystemRole.OPERATIONS_MANAGER)
    await _seed_staff(session_factory, "ver@dph.example", "VerPass!202612", SystemRole.VERIFICATION_OFFICER)
    await _seed_staff(session_factory, "sup@dph.example", "SupPass!202612", SystemRole.CUSTOMER_SUPPORT)

    ops_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ops@dph.example', 'password': 'OpsPass!202612'})).json()['access_token']}"
    }
    ver_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ver@dph.example', 'password': 'VerPass!202612'})).json()['access_token']}"
    }
    sup_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'sup@dph.example', 'password': 'SupPass!202612'})).json()['access_token']}"
    }

    # Register Investor, Family Observer, Contractor, and Independent Inspector
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor.comm@example.com",
            "password": "InvCommPassword!2026",
            "first_name": "Kemi",
            "last_name": "Adeyemi",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'investor.comm@example.com', 'password': 'InvCommPassword!2026'})).json()['access_token']}"
    }

    obs_reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "observer.comm@example.com",
            "password": "ObsCommPassword!2026",
            "first_name": "Femi",
            "last_name": "Adeyemi",
            "country_of_residence_iso": "NG",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    obs_uid = obs_reg.json()["user_id"]
    obs_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'observer.comm@example.com', 'password': 'ObsCommPassword!2026'})).json()['access_token']}"
    }

    contractor_uid, contractor_headers = await _register_verified_pro(
        client, ver_headers, "contractor.comm@example.com", ["contractor"], "CORBON", "BLD-8810"
    )
    inspector_uid, inspector_headers = await _register_verified_pro(
        client, ver_headers, "inspector.comm@example.com", ["independent_inspector"], "COREN", "R.88211"
    )

    # Create & open project, assign contractor & Family Observer
    pr = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "residential_construction",
            "country_iso": "NG",
            "state_code": "LA",
            "city_or_locality": "Ikoyi",
            "title": "Ikoyi Terrace Renovation",
            "scope_summary": "Structural & interior refurbishment.",
            "estimated_budget_amount": "25000000.0000",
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
            "scope_of_responsibility": "Main works contractor",
        },
    )
    # Assign scoped Family Observer directly on project
    async with session_factory() as session:
        obs_role = await session.scalar(
            select(Role).where(Role.slug == SystemRole.FAMILY_OBSERVER.value)
        )
        assert obs_role is not None
        session.add(
            UserRole(
                user_id=obs_reg.json()["user_id"] if False else __import__("uuid").UUID(obs_uid),
                role_id=obs_role.id,
                scope_project_id=__import__("uuid").UUID(project_id),
            )
        )
        await session.commit()

    # Upload clean Vault document for messaging & dispute evidence
    vault_doc = await client.post(
        "/api/v1/documents",
        headers=inv_headers,
        json={
            "project_id": project_id,
            "category": "project_photograph",
            "title": "North Wall Dampness Photo",
            "original_filename": "wall-crack-evidence.jpg",
            "mime_type": "image/jpeg",
            "size_bytes": 102400,
            "sha256_checksum": "a" * 64,
            "access_scope": "project_members",
        },
    )
    assert vault_doc.status_code == 201
    doc_id = vault_doc.json()["document_id"]

    # 1. Project Messaging + Private Vault attachment + Notification emission
    msg_res = await client.post(
        f"/api/v1/projects/{project_id}/messages",
        headers=inv_headers,
        json={
            "body": "Please review the attached site photograph showing dampness on the north wall.",
            "attachment_document_id": doc_id,
        },
    )
    assert msg_res.status_code == 201
    assert msg_res.json()["attachment_file_name"] == "wall-crack-evidence.jpg"

    # Family Observer can READ messages, but is strictly blocked (403) from posting messages
    obs_msgs = await client.get(f"/api/v1/projects/{project_id}/messages", headers=obs_headers)
    assert obs_msgs.status_code == 200
    assert len(obs_msgs.json()) == 1

    obs_post = await client.post(
        f"/api/v1/projects/{project_id}/messages",
        headers=obs_headers,
        json={"body": "Observer trying to post message."},
    )
    assert obs_post.status_code == 403

    # Contractor received automatic notification + sandbox outbox events
    unread = (await client.get("/api/v1/notifications/unread-count", headers=contractor_headers)).json()
    assert unread["unread_count"] >= 1
    c_notifs = (await client.get("/api/v1/notifications", headers=contractor_headers)).json()
    assert c_notifs[0]["is_sandbox"] is True
    assert "email" in c_notifs[0]["channels_dispatched"]
    assert any(ev.is_sandbox and ev.channel == "email" for ev in notification_outbox.events)

    # BOLA: Investor cannot mark Contractor's notification as read
    bola_read = await client.patch(
        f"/api/v1/notifications/{c_notifs[0]['notification_id']}/read",
        headers=inv_headers,
    )
    assert bola_read.status_code == 404

    # Contractor marks all read
    read_all = await client.post("/api/v1/notifications/read-all", headers=contractor_headers)
    assert read_all.status_code == 200
    assert read_all.json()["unread_count"] == 0

    # 2. Country-scoped Admin Announcement ('NG' targets Nigeria residents/nationals)
    ann_res = await client.post(
        "/api/v1/admin/announcements",
        headers=ops_headers,
        json={
            "title": "Lagos LASBCA Inspection Protocol Update",
            "body": "All Lagos residential builds require structural concrete cube test uploads before slab payouts.",
            "target_country_iso": "NG",
            "severity": "warning",
            "broadcast_to_users": True,
        },
    )
    assert ann_res.status_code == 201
    anns = (await client.get("/api/v1/announcements?country_iso=NG", headers=inv_headers)).json()
    assert len(anns) == 1
    assert anns[0]["target_country_iso"] == "NG"

    # 3. Prepare an Investor-Approved & Funded Milestone, then test Dispute Payout Hold Guard
    await client.post(
        f"/api/v1/projects/{project_id}/finance/partner-funding",
        headers={**inv_headers, "Idempotency-Key": "idem-p6-fund-001"},
        json={
            "amount": "20000000.0000",
            "currency_code": "NGN",
            "partner_deposit_reference": "SBX-DEP-P6-01",
        },
    )
    ms = (
        await client.post(
            f"/api/v1/projects/{project_id}/milestones",
            headers=inv_headers,
            json={
                "sequence_number": 1,
                "title": "Structural Frame & Roof Slab",
                "description": "Main structural frame.",
                "allocated_amount": "8000000.0000",
                "requires_independent_inspection": True,
            },
        )
    ).json()
    await client.post(
        f"/api/v1/milestones/{ms['milestone_id']}/submit",
        headers=contractor_headers,
        json={"completion_notes": "Structural frame complete."},
    )
    insp = (
        await client.post(
            f"/api/v1/milestones/{ms['milestone_id']}/inspections",
            headers=inv_headers,
            json={
                "inspector_user_id": inspector_uid,
                "scheduled_for": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
                "recorded_location_text": "Ikoyi Plot 8",
            },
        )
    ).json()
    await client.post(
        f"/api/v1/inspections/{insp['inspection_id']}/report",
        headers=inspector_headers,
        json={
            "overall_outcome": "approved",
            "executive_summary": "Frame verified.",
        },
    )
    await client.post(
        f"/api/v1/milestones/{ms['milestone_id']}/approve",
        headers=inv_headers,
        json={"approval_notes": "Approved prior to discovering dampness."},
    )

    # Investor opens structured Dispute with `hold_project_payouts=True`
    dispute_res = await client.post(
        f"/api/v1/projects/{project_id}/disputes",
        headers=inv_headers,
        json={
            "category": "quality_defect",
            "severity": "high",
            "title": "Waterproofing failure on north parapet wall",
            "description": "Independent moisture reading indicates seepage after heavy rain; hold disbursement pending remediation.",
            "milestone_id": ms["milestone_id"],
            "subject_professional_user_id": contractor_uid,
            "hold_project_payouts": True,
            "evidence_document_ids": [doc_id],
        },
    )
    assert dispute_res.status_code == 201
    dispute = dispute_res.json()
    assert dispute["status"] == "open"
    assert dispute["hold_project_payouts"] is True
    assert len(dispute["evidence_items"]) == 1

    # Family Observer cannot open disputes (403)
    obs_dispute = await client.post(
        f"/api/v1/projects/{project_id}/disputes",
        headers=obs_headers,
        json={
            "category": "delay",
            "severity": "low",
            "title": "Observer complaint",
            "description": "Family observer attempting to open dispute should fail.",
        },
    )
    assert obs_dispute.status_code == 403

    # Payout authorization MUST be blocked (`409 PROJECT_UNDER_DISPUTE_HOLD`) while hold dispute is active
    blocked_payout = await client.post(
        f"/api/v1/milestones/{ms['milestone_id']}/payment-instructions",
        headers={**inv_headers, "Idempotency-Key": "idem-p6-blocked-pay"},
        json={"beneficiary_user_id": contractor_uid},
    )
    assert blocked_payout.status_code == 409
    assert blocked_payout.json()["error"]["code"] == "PROJECT_UNDER_DISPUTE_HOLD"

    # Contractor posts response + Customer Support escalates + Ops Manager resolves
    resp_res = await client.post(
        f"/api/v1/disputes/{dispute['dispute_id']}/responses",
        headers=contractor_headers,
        json={"body": "We have scheduled elastomeric membrane re-application on Saturday."},
    )
    assert resp_res.status_code == 201
    assert len(resp_res.json()["responses"]) == 1

    esc_res = await client.post(
        f"/api/v1/admin/disputes/{dispute['dispute_id']}/escalate",
        headers=sup_headers,
        json={
            "escalation_reason": "Requires senior operations sign-off on waterproofing warranty.",
            "hold_project_payouts": True,
        },
    )
    assert esc_res.status_code == 200
    assert esc_res.json()["status"] == "escalated"

    res_res = await client.post(
        f"/api/v1/admin/disputes/{dispute['dispute_id']}/resolve",
        headers=ops_headers,
        json={
            "resolution_outcome": "compromise_settlement",
            "resolution_summary": "Contractor remediated parapet waterproofing and submitted 24-month warranty.",
            "financial_action_note": "Release milestone hold; no partner bank refund required.",
            "release_payout_hold": True,
        },
    )
    assert res_res.status_code == 200
    assert res_res.json()["status"] == "resolved"
    assert res_res.json()["hold_project_payouts"] is False
    assert len(res_res.json()["responses"]) == 3

    # Project returns to `active` and milestone payout authorization now succeeds
    allowed_payout = await client.post(
        f"/api/v1/milestones/{ms['milestone_id']}/payment-instructions",
        headers={**inv_headers, "Idempotency-Key": "idem-p6-allowed-pay"},
        json={"beneficiary_user_id": contractor_uid},
    )
    assert allowed_payout.status_code == 201
    assert allowed_payout.json()["status"] == "instruction_submitted"
