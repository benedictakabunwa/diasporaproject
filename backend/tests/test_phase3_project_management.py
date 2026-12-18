"""End-to-end Phase 3 backend integration tests:
Categories, Countries, Verified Marketplace, Project Requests, Operations Conversion,
Proposals & Exact-Decimal Quotations, BOLA/IDOR isolation, Family Observer read-only enforcement,
Project Budgets, and Dual-Party Versioned Contracts.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db_session
from app.core.roles import SystemRole
from app.core.security import hash_password
from app.main import create_application
from app.models import Base, Role, User, UserProfile, UserRole
from app.services.seed_foundation import seed_phase1_foundation


@pytest.fixture
async def phase3_client() -> AsyncGenerator[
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


async def _seed_staff_user(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    email: str,
    password: str,
    role_enum: SystemRole,
) -> None:
    async with session_factory() as session:
        role = await session.scalar(select(Role).where(Role.slug == role_enum.value))
        assert role is not None
        user = User(
            email=email,
            password_hash=hash_password(password),
            is_email_verified=True,
        )
        session.add(user)
        await session.flush()
        session.add(
            UserProfile(
                user_id=user.id,
                first_name="Staff",
                last_name=role_enum.name.title(),
                country_of_residence_iso="NG",
                nationality_iso="NG",
            )
        )
        session.add(UserRole(user_id=user.id, role_id=role.id))
        await session.commit()


@pytest.mark.asyncio
async def test_countries_and_extensible_project_categories(
    phase3_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase3_client

    countries_res = await client.get("/api/v1/countries")
    assert countries_res.status_code == 200
    ng = countries_res.json()[0]
    assert ng["iso_code"] == "NG"
    assert "NGN" in ng["supported_currencies"]
    assert any(st["code"] == "LA" for st in ng["states"])

    # Active categories exclude post-MVP `business_establishment` by default
    active_cats = await client.get("/api/v1/categories")
    assert active_cats.status_code == 200
    active_slugs = {c["slug"] for c in active_cats.json()}
    assert "land_property_acquisition" in active_slugs
    assert "residential_construction" in active_slugs
    assert "business_establishment" not in active_slugs

    all_cats = await client.get("/api/v1/categories?include_inactive=true")
    all_slugs = {c["slug"] for c in all_cats.json()}
    assert "business_establishment" in all_slugs

    # Operations Manager creates an extensible new category dynamically
    await _seed_staff_user(
        session_factory,
        email="ops@dph.example",
        password="OpsManagerPassword!2026",
        role_enum=SystemRole.OPERATIONS_MANAGER,
    )
    ops_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ops@dph.example", "password": "OpsManagerPassword!2026"},
    )
    ops_headers = {"Authorization": f"Bearer {ops_login.json()['access_token']}"}

    new_cat = await client.post(
        "/api/v1/admin/categories",
        headers=ops_headers,
        json={
            "slug": "solar_energy_installation",
            "name": "Solar & Renewable Microgrid Installation",
            "description": "Hybrid solar inverter and battery storage projects for diaspora homes.",
            "mvp_stage": "expansion",
            "is_active": True,
            "requirements_schema": {"required_fields": ["inverter_capacity_kva"]},
        },
    )
    assert new_cat.status_code == 201
    assert new_cat.json()["slug"] == "solar_energy_installation"


@pytest.mark.asyncio
async def test_full_phase3_project_proposal_budget_contract_and_observer_lifecycle(
    phase3_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase3_client

    # Seed Operations Manager & Verification Officer
    await _seed_staff_user(
        session_factory,
        email="ops.lead@dph.example",
        password="OpsLeadPassword!2026",
        role_enum=SystemRole.OPERATIONS_MANAGER,
    )
    await _seed_staff_user(
        session_factory,
        email="ver.officer@dph.example",
        password="VerOfficerPassword!2026",
        role_enum=SystemRole.VERIFICATION_OFFICER,
    )
    ops_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "ops.lead@dph.example", "password": "OpsLeadPassword!2026"},
        )
    ).json()["access_token"]
    ver_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "ver.officer@dph.example", "password": "VerOfficerPassword!2026"},
        )
    ).json()["access_token"]
    ops_headers = {"Authorization": f"Bearer {ops_token}"}
    ver_headers = {"Authorization": f"Bearer {ver_token}"}

    # 1. Register Owning Diaspora Investor + Unrelated Second Investor + Contractor
    inv_reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "ngozi.diaspora@example.com",
            "password": "NgoziSecurePassword!2026",
            "first_name": "Ngozi",
            "last_name": "Okafor",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    assert inv_reg.status_code == 201
    inv_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "ngozi.diaspora@example.com", "password": "NgoziSecurePassword!2026"},
        )
    ).json()["access_token"]
    inv_headers = {"Authorization": f"Bearer {inv_token}"}

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "other.investor@example.com",
            "password": "OtherInvestorPass!2026",
            "first_name": "Femi",
            "last_name": "Balogun",
            "country_of_residence_iso": "US",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    other_inv_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "other.investor@example.com", "password": "OtherInvestorPass!2026"},
        )
    ).json()["access_token"]
    other_inv_headers = {"Authorization": f"Bearer {other_inv_token}"}

    prof_reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "builder.lagos@example.com",
            "password": "BuilderPassword!2026",
            "first_name": "Emeka",
            "last_name": "Nnamdi",
            "country_of_residence_iso": "NG",
            "nationality_iso": "NG",
            "account_type": "professional",
            "professional_capabilities": ["contractor", "engineer"],
        },
    )
    prof_user_id = prof_reg.json()["user_id"]
    prof_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "builder.lagos@example.com", "password": "BuilderPassword!2026"},
        )
    ).json()["access_token"]
    prof_headers = {"Authorization": f"Bearer {prof_token}"}

    # 2. Investor submits Residential Construction Project Request (45,000,000.0000 NGN)
    req_res = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "residential_construction",
            "country_iso": "NG",
            "state_code": "LA",
            "city_or_locality": "Lekki Phase 2",
            "address_or_plot_hint": "Block 14, Plot 7",
            "title": "4-Bedroom Detached Duplex with BQ",
            "scope_summary": "Substructure, superstructure, roofing, MEP, and full finishing.",
            "specific_requirements": {"bedrooms": 4, "has_existing_titled_land": True},
            "estimated_budget_amount": "45000000.0000",
            "currency_code": "NGN",
            "desired_timeline_months": 10,
        },
    )
    assert req_res.status_code == 201
    request_id = req_res.json()["id"]

    # 3. Operations reviews and converts ProjectRequest -> active RFP Project
    conv_res = await client.post(
        f"/api/v1/admin/project-requests/{request_id}/review",
        headers=ops_headers,
        json={
            "decision": "approve_and_open_project",
            "review_notes": "Scope and NGN budget ceiling validated; opened for verified contractor proposals.",
        },
    )
    assert conv_res.status_code == 200
    project_id = conv_res.json()["converted_project_id"]
    assert project_id is not None

    # 4. Unverified professional is strictly blocked from viewing RFP opportunities or bidding
    unver_opp = await client.get("/api/v1/projects/opportunities", headers=prof_headers)
    assert unver_opp.status_code == 403
    assert unver_opp.json()["error"]["code"] == "PROFESSIONAL_NOT_VERIFIED"

    # Submit onboarding & have Verification Officer approve
    onb = await client.post(
        "/api/v1/professionals/onboarding",
        headers=prof_headers,
        json={
            "business_name": "Nnamdi Builders & Civil Works Ltd",
            "business_registration_number": "RC-882910",
            "headline": "CORBON & COREN Registered Residential Builder",
            "bio": "12 years executing residential duplexes across Lekki and Ikoyi.",
            "years_of_experience": 12,
            "service_country_iso": "NG",
            "service_states": ["LA"],
            "service_categories": ["general_contracting", "structural_engineering"],
            "licences": [{"regulatory_body": "CORBON", "licence_number": "BLD-3321"}],
        },
    )
    prof_profile_id = onb.json()["profile_id"]
    ver_req_id = onb.json()["verification_request_id"]

    await client.post(
        f"/api/v1/admin/verifications/{ver_req_id}/decision",
        headers=ver_headers,
        json={"decision_status": "verified", "review_notes": "CORBON BLD-3321 confirmed."},
    )

    # Individual marketplace profile detail endpoint now resolves cleanly
    prof_detail = await client.get(f"/api/v1/professionals/directory/{prof_profile_id}")
    assert prof_detail.status_code == 200
    assert prof_detail.json()["is_verified_badge_active"] is True

    # 5. Verified professional views RFP opportunity & tests currency-mixing block
    opps = await client.get("/api/v1/projects/opportunities", headers=prof_headers)
    assert opps.status_code == 200
    assert len(opps.json()) == 1
    assert opps.json()[0]["project_id"] == project_id

    mismatch_bid = await client.post(
        f"/api/v1/projects/{project_id}/proposals",
        headers=prof_headers,
        json={
            "proposed_role": "contractor",
            "executive_summary": "USD bid on NGN project",
            "approach_and_deliverables": "Full construction works across 5 stages.",
            "estimated_duration_days": 280,
            "currency_code": "USD",
            "line_items": [
                {"description": "Foundation", "unit": "lot", "quantity": "1", "unit_price": "25000"}
            ],
        },
    )
    assert mismatch_bid.status_code == 400
    assert mismatch_bid.json()["error"]["code"] == "CURRENCY_MISMATCH"

    # Submit valid NGN itemised proposal: (1 * 12,500,000.2500) + (2 * 8,750,000.1250) = 30,000,000.5000 + 2,250,000.0375 tax = 32,250,000.5375
    prop_res = await client.post(
        f"/api/v1/projects/{project_id}/proposals",
        headers=prof_headers,
        json={
            "proposed_role": "contractor",
            "executive_summary": "Turnkey Substructure & Superstructure Execution",
            "approach_and_deliverables": "Raft foundation, blockwork, reinforced columns, and roof carcass.",
            "estimated_duration_days": 240,
            "currency_code": "NGN",
            "tax_amount": "2250000.0375",
            "validity_days": 45,
            "line_items": [
                {
                    "description": "Raft Foundation & Damp Proofing",
                    "unit": "lot",
                    "quantity": "1.0000",
                    "unit_price": "12500000.2500",
                },
                {
                    "description": "Ground & First Floor Superstructure Slabs",
                    "unit": "floor",
                    "quantity": "2.0000",
                    "unit_price": "8750000.1250",
                },
            ],
        },
    )
    assert prop_res.status_code == 201
    proposal = prop_res.json()
    proposal_id = proposal["proposal_id"]
    assert proposal["quotation"]["subtotal_amount"] == "30000000.5000"
    assert proposal["total_quoted_amount"] == "32250000.5375"

    # 6. BOLA/IDOR check: Unrelated investor cannot read project workspace or budget
    bola_res = await client.get(f"/api/v1/projects/{project_id}", headers=other_inv_headers)
    assert bola_res.status_code == 403
    assert bola_res.json()["error"]["code"] == "PROJECT_ACCESS_DENIED"

    # 7. Family Observer attached to project: read succeeds, proposal/budget/contract mutations fail with 403
    async with session_factory() as session:
        sister = User(
            email="sister.observer@example.com",
            password_hash=hash_password("SisterObserver!2026"),
        )
        session.add(sister)
        await session.flush()
        session.add(
            UserProfile(
                user_id=sister.id,
                first_name="Amaka",
                last_name="Okafor",
                country_of_residence_iso="NG",
                nationality_iso="NG",
            )
        )
        await session.commit()

    attach_obs = await client.post(
        f"/api/v1/projects/{project_id}/observers",
        headers=inv_headers,
        json={"observer_email": "sister.observer@example.com", "scope_project_id": project_id},
    )
    assert attach_obs.status_code == 201
    assert attach_obs.json()["is_read_only"] is True

    obs_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "sister.observer@example.com", "password": "SisterObserver!2026"},
        )
    ).json()["access_token"]
    obs_headers = {"Authorization": f"Bearer {obs_token}"}

    obs_read = await client.get(f"/api/v1/projects/{project_id}", headers=obs_headers)
    assert obs_read.status_code == 200
    assert obs_read.json()["status"] == "proposal_received"

    obs_illegal_accept = await client.post(
        f"/api/v1/projects/{project_id}/proposals/{proposal_id}/decision",
        headers=obs_headers,
        json={"decision": "accepted", "decision_notes": "Observer trying to accept bid"},
    )
    assert obs_illegal_accept.status_code == 403
    assert obs_illegal_accept.json()["error"]["code"] == "FAMILY_OBSERVER_READ_ONLY"

    # 8. Owning Investor accepts proposal -> commits budget & advances to `contract_preparation`
    accept_res = await client.post(
        f"/api/v1/projects/{project_id}/proposals/{proposal_id}/decision",
        headers=inv_headers,
        json={
            "decision": "accepted",
            "decision_notes": "Competitive itemised pricing and verified CORBON credentials.",
        },
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["status"] == "accepted"

    budget_res = await client.post(
        f"/api/v1/projects/{project_id}/budget/approve", headers=inv_headers
    )
    assert budget_res.status_code == 200
    budget = budget_res.json()
    assert budget["status"] == "approved"
    assert budget["total_committed_amount"] == "32250000.5375"
    assert budget["remaining_uncommitted_ceiling"] == "12749999.4625"

    # 9. Prepare Contract v1, amend to v2, enforce dual-party sign-off -> `executed` & project `awaiting_funding`
    ctr_res = await client.post(
        f"/api/v1/projects/{project_id}/contracts",
        headers=inv_headers,
        json={
            "proposal_id": proposal_id,
            "professional_user_id": prof_user_id,
            "title": "Main Residential Construction Contract — Lekki Duplex",
            "contract_value": "32250000.5375",
            "currency_code": "NGN",
            "scope_and_deliverables": "v1: Execute foundation and superstructure per COREN drawings.",
            "payment_terms_summary": "Milestone-based payouts strictly post independent inspection.",
        },
    )
    assert ctr_res.status_code == 201
    contract_id = ctr_res.json()["contract_id"]

    # Amend to Version 2
    v2_res = await client.post(
        f"/api/v1/contracts/{contract_id}/versions",
        headers=inv_headers,
        json={
            "scope_and_deliverables": "v2: Execute foundation, superstructure, and roof carcass with cube test certificates.",
            "payment_terms_summary": "4 inspected milestones via licensed banking partner.",
            "document_vault_reference": "vault://contracts/lekki_v2.pdf",
        },
    )
    assert v2_res.status_code == 201
    assert v2_res.json()["current_version_number"] == 2
    assert len(v2_res.json()["versions"]) == 2

    # Investor cannot execute before Professional accepts v2
    premature = await client.post(
        f"/api/v1/contracts/{contract_id}/investor-approve", headers=inv_headers
    )
    assert premature.status_code == 409
    assert premature.json()["error"]["code"] == "PROFESSIONAL_ACCEPTANCE_REQUIRED_FIRST"

    # Professional accepts v2
    prof_sign = await client.post(
        f"/api/v1/contracts/{contract_id}/professional-accept", headers=prof_headers
    )
    assert prof_sign.status_code == 200
    assert prof_sign.json()["status"] == "awaiting_investor_approval"

    # Investor approves v2 -> Contract `executed`, Project advances to `awaiting_funding`
    inv_sign = await client.post(
        f"/api/v1/contracts/{contract_id}/investor-approve", headers=inv_headers
    )
    assert inv_sign.status_code == 200
    assert inv_sign.json()["status"] == "executed"

    final_ws = await client.get(f"/api/v1/projects/{project_id}", headers=inv_headers)
    assert final_ws.status_code == 200
    ws = final_ws.json()
    assert ws["status"] == "awaiting_funding"
    transition_targets = [t["to_status"] for t in ws["transitions"]]
    assert transition_targets == [
        "awaiting_proposals",
        "proposal_received",
        "contract_preparation",
        "awaiting_funding",
    ]
