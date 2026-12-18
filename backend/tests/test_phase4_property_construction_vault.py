"""End-to-end Phase 4 backend integration tests:
1. Private Document Vault: MIME/size validation, versioning, malware quarantine, expiring signed URLs, access logs.
2. MVP 1 Land & Property Due Diligence: 4-tier epistemology (`document_uploaded` -> `check_requested` -> `check_completed` -> `independently_confirmed`), qualified discipline enforcement (NBA Lawyer vs SURCON Surveyor), risk escalation, Investor decision.
3. MVP 2 Construction Execution: Multi-section Decimal BOQs, Progress Updates, Milestones, Hard Conflict-of-Interest (COI) Guard, NDPA GPS Consent enforcement, Defect Rejection, Versioned Reinspection Loop, and Investor Milestone Approval Gate.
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
from app.integrations.storage_and_malware import EICAR_TEST_SIGNATURE_SHA256
from app.main import create_application
from app.models import AuditLog, Base, DocumentAccessLog, Role, User, UserProfile, UserRole
from app.services.seed_foundation import seed_phase1_foundation


@pytest.fixture
async def phase4_client() -> AsyncGenerator[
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


async def _register_and_verify_specialist(
    client: AsyncClient,
    ver_headers: dict[str, str],
    *,
    email: str,
    capabilities: list[str],
    regulatory_body: str,
    licence_number: str,
) -> tuple[str, dict[str, str]]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SpecialistSecure!2026",
            "first_name": "Verified",
            "last_name": regulatory_body,
            "country_of_residence_iso": "NG",
            "nationality_iso": "NG",
            "account_type": "professional",
            "professional_capabilities": capabilities,
        },
    )
    assert reg.status_code == 201
    uid = reg.json()["user_id"]
    tok = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "SpecialistSecure!2026"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    onb = await client.post(
        "/api/v1/professionals/onboarding",
        headers=headers,
        json={
            "business_name": f"{regulatory_body} Practice Ltd",
            "headline": f"Verified {regulatory_body} Specialist",
            "bio": "10+ years of verified practice in Lagos and Abuja.",
            "years_of_experience": 10,
            "service_country_iso": "NG",
            "service_states": ["LA", "FC"],
            "service_categories": ["general_contracting"],
            "licences": [{"regulatory_body": regulatory_body, "licence_number": licence_number}],
        },
    )
    assert onb.status_code == 201
    ver_req_id = onb.json()["verification_request_id"]
    dec = await client.post(
        f"/api/v1/admin/verifications/{ver_req_id}/decision",
        headers=ver_headers,
        json={"decision_status": "verified", "review_notes": f"{regulatory_body} confirmed."},
    )
    assert dec.status_code == 200
    return uid, headers


@pytest.mark.asyncio
async def test_private_vault_and_mvp1_four_tier_property_due_diligence(
    phase4_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase4_client

    await _seed_staff(session_factory, "ops@dph.example", "OpsPass!202612", SystemRole.OPERATIONS_MANAGER)
    await _seed_staff(session_factory, "ver@dph.example", "VerPass!202612", SystemRole.VERIFICATION_OFFICER)

    ops_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ops@dph.example', 'password': 'OpsPass!202612'})).json()['access_token']}"
    }
    ver_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ver@dph.example', 'password': 'VerPass!202612'})).json()['access_token']}"
    }

    # Investor creates MVP 1 Land Acquisition project
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor.land@example.com",
            "password": "LandInvestor!2026",
            "first_name": "Bolanle",
            "last_name": "Adebayo",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'investor.land@example.com', 'password': 'LandInvestor!2026'})).json()['access_token']}"
    }

    pr = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "land_property_acquisition",
            "country_iso": "NG",
            "state_code": "LA",
            "city_or_locality": "Ibeju-Lekki",
            "title": "650sqm Residential Plot Due Diligence",
            "scope_summary": "Full title search, SURCON charting, and NBA legal opinion.",
            "estimated_budget_amount": "28000000.0000",
            "currency_code": "NGN",
        },
    )
    conv = await client.post(
        f"/api/v1/admin/project-requests/{pr.json()['id']}/review",
        headers=ops_headers,
        json={"decision": "approve_and_open_project", "review_notes": "Opened for due diligence."},
    )
    project_id = conv.json()["converted_project_id"]

    # 1. Private Vault: Reject executable MIME, accept clean PDF, quarantine EICAR
    bad_mime = await client.post(
        "/api/v1/documents",
        headers=inv_headers,
        json={
            "project_id": project_id,
            "category": "property_title_document",
            "title": "Malicious Executable",
            "original_filename": "payload.exe",
            "mime_type": "application/x-msdownload",
            "size_bytes": 4096,
            "sha256_checksum": "a" * 64,
        },
    )
    assert bad_mime.status_code == 400
    assert bad_mime.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

    infected_doc = await client.post(
        "/api/v1/documents",
        headers=inv_headers,
        json={
            "project_id": project_id,
            "category": "property_title_document",
            "title": "Quarantined Scan Test",
            "original_filename": "eicar_test.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 2048,
            "sha256_checksum": EICAR_TEST_SIGNATURE_SHA256,
        },
    )
    assert infected_doc.status_code == 201
    infected_id = infected_doc.json()["document_id"]
    dl_blocked = await client.get(
        f"/api/v1/documents/{infected_id}/download-link", headers=inv_headers
    )
    assert dl_blocked.status_code == 403
    assert dl_blocked.json()["error"]["code"] == "DOCUMENT_QUARANTINED_OR_UNSCANNED"

    clean_doc = await client.post(
        "/api/v1/documents",
        headers=inv_headers,
        json={
            "project_id": project_id,
            "category": "property_title_document",
            "title": "Vendor Claimed Deed of Assignment",
            "original_filename": "deed_of_assignment.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 512000,
            "sha256_checksum": "b" * 64,
        },
    )
    assert clean_doc.status_code == 201
    clean_doc_id = clean_doc.json()["document_id"]

    # Append v2 and generate expiring signed download URL + verify access log
    v2_doc = await client.post(
        f"/api/v1/documents/{clean_doc_id}/versions",
        headers=inv_headers,
        json={
            "original_filename": "deed_of_assignment_certified_scan.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 612000,
            "sha256_checksum": "c" * 64,
        },
    )
    assert v2_doc.status_code == 201
    assert v2_doc.json()["current_version_number"] == 2

    dl_ok = await client.get(
        f"/api/v1/documents/{clean_doc_id}/download-link", headers=inv_headers
    )
    assert dl_ok.status_code == 200
    stream_url = dl_ok.json()["expiring_download_url"]
    stream_check = await client.get(stream_url)
    assert stream_check.status_code == 200
    assert stream_check.json()["status"] == "authorized_private_stream"

    async with session_factory() as session:
        logs = (
            await session.scalars(
                select(DocumentAccessLog).where(DocumentAccessLog.document_id.is_not(None))
            )
        ).all()
        assert len(logs) == 1
        assert logs[0].version_number == 2

    # 2. MVP 1 Four-Tier Property Due Diligence
    lawyer_uid, lawyer_headers = await _register_and_verify_specialist(
        client,
        ver_headers,
        email="nba.lawyer@example.com",
        capabilities=["property_lawyer"],
        regulatory_body="NBA",
        licence_number="SCN-77219",
    )
    surveyor_uid, surveyor_headers = await _register_and_verify_specialist(
        client,
        ver_headers,
        email="surcon.surveyor@example.com",
        capabilities=["land_surveyor"],
        regulatory_body="SURCON",
        licence_number="SUR-4109",
    )

    prop_res = await client.post(
        f"/api/v1/projects/{project_id}/properties",
        headers=inv_headers,
        json={
            "title": "Plot 19, Scheme 2 Excision Layout",
            "state_code": "LA",
            "city_or_locality": "Ibeju-Lekki",
            "address_or_plot_description": "Plot 19 off Coastal Road",
            "land_area_sqm": "650.00",
            "claimed_title_type": "Registered Deed of Assignment + Gazette",
            "seller_or_vendor_name": "Eko Coastal Estates Ltd",
            "asking_price_amount": "25000000.0000",
            "currency_code": "NGN",
        },
    )
    assert prop_res.status_code == 201
    property_id = prop_res.json()["property_id"]

    # Tier 1: Attach document -> strictly `document_uploaded`
    tier1 = await client.post(
        f"/api/v1/properties/{property_id}/documents",
        headers=inv_headers,
        json={
            "document_id": clean_doc_id,
            "document_role": "title_deed",
            "notes": "Vendor-supplied copy; unverified.",
        },
    )
    assert tier1.status_code == 201
    assert tier1.json()["documents"][0]["evidence_stage"] == "document_uploaded"

    # Reject assigning Surveyor to a Legal Opinion check
    wrong_role = await client.post(
        f"/api/v1/properties/{property_id}/verifications",
        headers=inv_headers,
        json={
            "verification_type": "qualified_legal_opinion",
            "assigned_specialist_user_id": surveyor_uid,
        },
    )
    assert wrong_role.status_code == 400
    assert wrong_role.json()["error"]["code"] == "QUALIFIED_DISCIPLINE_REQUIRED"

    # Tier 2: Request Survey Charting (SURCON) and Legal Opinion (NBA) -> `check_requested`
    surv_check = await client.post(
        f"/api/v1/properties/{property_id}/verifications",
        headers=inv_headers,
        json={
            "verification_type": "survey_and_boundary_charting",
            "assigned_specialist_user_id": surveyor_uid,
        },
    )
    legal_check = await client.post(
        f"/api/v1/properties/{property_id}/verifications",
        headers=inv_headers,
        json={
            "verification_type": "qualified_legal_opinion",
            "assigned_specialist_user_id": lawyer_uid,
        },
    )
    assert surv_check.status_code == 201 and surv_check.json()["evidence_stage"] == "check_requested"
    assert legal_check.status_code == 201 and legal_check.json()["evidence_stage"] == "check_requested"

    # Tier 3: Specialists submit findings -> `check_completed`
    surv_rep = await client.patch(
        f"/api/v1/property-verifications/{surv_check.json()['verification_id']}/report",
        headers=surveyor_headers,
        json={
            "finding_outcome": "clear_no_adverse_findings",
            "risk_classification": "low",
            "registry_or_charting_reference": "OSG-LA-CHART-2026-8812",
            "findings_summary": "Beacons verified on ground; coordinates fall cleanly inside Gazette excision.",
        },
    )
    assert surv_rep.status_code == 200 and surv_rep.json()["evidence_stage"] == "check_completed"

    legal_rep = await client.patch(
        f"/api/v1/property-verifications/{legal_check.json()['verification_id']}/report",
        headers=lawyer_headers,
        json={
            "finding_outcome": "caveats_requiring_remediation",
            "risk_classification": "moderate",
            "registry_or_charting_reference": "LA-LANDS-SEARCH-99401",
            "findings_summary": "Root of title confirmed at Alausa Lands Registry; Governor's Consent perfection required post-closing.",
            "legal_or_technical_opinion": "Proceed subject to holding 15% perfection retention.",
            "evidence_document_ids": [clean_doc_id],
        },
    )
    assert legal_rep.status_code == 200

    # Tier 4: Verification Officer independently confirms legal check -> `independently_confirmed`
    tier4 = await client.post(
        f"/api/v1/admin/property-verifications/{legal_check.json()['verification_id']}/confirm",
        headers=ver_headers,
        json={"confirmation_notes": "Verified NBA seal and Alausa search receipt reference."},
    )
    assert tier4.status_code == 200
    assert tier4.json()["evidence_stage"] == "independently_confirmed"

    # Investor approves property acquisition after inspecting 4-tier evidence
    inv_dec = await client.post(
        f"/api/v1/properties/{property_id}/investor-decision",
        headers=inv_headers,
        json={
            "decision": "investor_approved",
            "decision_notes": "Approved based on SURCON charting and NBA legal opinion.",
        },
    )
    assert inv_dec.status_code == 200
    assert inv_dec.json()["overall_risk_classification"] == "moderate"
    assert inv_dec.json()["acquisition_status"] == "investor_approved"


@pytest.mark.asyncio
async def test_mvp2_boq_milestones_coi_guard_defect_reinspection_and_approval_gate(
    phase4_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase4_client

    await _seed_staff(session_factory, "ops2@dph.example", "OpsPass!202612", SystemRole.OPERATIONS_MANAGER)
    await _seed_staff(session_factory, "ver2@dph.example", "VerPass!202612", SystemRole.VERIFICATION_OFFICER)

    ops_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ops2@dph.example', 'password': 'OpsPass!202612'})).json()['access_token']}"
    }
    ver_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'ver2@dph.example', 'password': 'VerPass!202612'})).json()['access_token']}"
    }

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor.build@example.com",
            "password": "BuildInvestor!2026",
            "first_name": "Damilola",
            "last_name": "Kalu",
            "country_of_residence_iso": "CA",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_headers = {
        "Authorization": f"Bearer {(await client.post('/api/v1/auth/login', json={'email': 'investor.build@example.com', 'password': 'BuildInvestor!2026'})).json()['access_token']}"
    }

    # Contractor ALSO registers with `independent_inspector` capability to test hard COI block!
    contractor_uid, contractor_headers = await _register_and_verify_specialist(
        client,
        ver_headers,
        email="conflicted.builder@example.com",
        capabilities=["contractor", "independent_inspector"],
        regulatory_body="CORBON",
        licence_number="BLD-9012",
    )
    # Unconflicted third-party Independent Inspector
    inspector_uid, inspector_headers = await _register_and_verify_specialist(
        client,
        ver_headers,
        email="independent.inspector@example.com",
        capabilities=["independent_inspector", "engineer"],
        regulatory_body="COREN",
        licence_number="R.77102",
    )

    pr = await client.post(
        "/api/v1/projects/requests",
        headers=inv_headers,
        json={
            "category_slug": "residential_construction",
            "country_iso": "NG",
            "state_code": "FC",
            "city_or_locality": "Guzape, Abuja",
            "title": "5-Bedroom Contemporary Villa",
            "scope_summary": "Substructure, frame, roof, MEP, finishes.",
            "estimated_budget_amount": "85000000.0000",
            "currency_code": "NGN",
        },
    )
    conv = await client.post(
        f"/api/v1/admin/project-requests/{pr.json()['id']}/review",
        headers=ops_headers,
        json={"decision": "approve_and_open_project", "review_notes": "Approved."},
    )
    project_id = conv.json()["converted_project_id"]

    # Assign Contractor to project
    await client.post(
        f"/api/v1/projects/{project_id}/assignments",
        headers=inv_headers,
        json={
            "professional_user_id": contractor_uid,
            "assigned_role": "contractor",
            "scope_of_responsibility": "Main building contractor",
        },
    )

    # 1. Submit & approve multi-section Decimal BOQ
    boq_res = await client.post(
        f"/api/v1/projects/{project_id}/boqs",
        headers=contractor_headers,
        json={
            "title": "Main Villa Bill of Quantities v1",
            "currency_code": "NGN",
            "contingency_amount": "1500000.0000",
            "tax_amount": "1000000.0000",
            "sections": [
                {
                    "section_name": "Element 1 — Substructure",
                    "items": [
                        {
                            "item_code": "A1.1",
                            "description": "Trench excavation & blinding",
                            "material_specification": "C15 concrete blinding",
                            "unit": "m3",
                            "quantity": "120.5000",
                            "unit_rate": "45000.0000",
                        },
                        {
                            "item_code": "A1.2",
                            "description": "Reinforced raft concrete",
                            "material_specification": "C30 concrete + Y16 high-yield rebar",
                            "unit": "m3",
                            "quantity": "200.0000",
                            "unit_rate": "95000.0000",
                        },
                    ],
                }
            ],
        },
    )
    assert boq_res.status_code == 201
    # 120.5 * 45,000 = 5,422,500 + (200 * 95,000 = 19,000,000) = 24,422,500 + 2,500,000 = 26,922,500.0000
    assert boq_res.json()["subtotal_amount"] == "24422500.0000"
    assert boq_res.json()["total_amount"] == "26922500.0000"

    boq_app = await client.post(
        f"/api/v1/boqs/{boq_res.json()['boq_id']}/approve", headers=inv_headers
    )
    assert boq_app.status_code == 200 and boq_app.json()["status"] == "investor_approved"

    # 2. Create Milestone #1, post Progress Update, and submit completion
    ms_res = await client.post(
        f"/api/v1/projects/{project_id}/milestones",
        headers=inv_headers,
        json={
            "sequence_number": 1,
            "title": "Substructure & Raft Foundation Slab",
            "description": "Excavation, rebar fixing, blinding, and C30 raft pour.",
            "allocated_amount": "24422500.0000",
            "requires_independent_inspection": True,
        },
    )
    assert ms_res.status_code == 201
    milestone_id = ms_res.json()["milestone_id"]

    prog_res = await client.post(
        f"/api/v1/projects/{project_id}/progress-updates",
        headers=contractor_headers,
        json={
            "milestone_id": milestone_id,
            "headline": "Rebar cage completed and concrete batching ready",
            "progress_percentage": 80,
            "narrative_report": "Y16 reinforcement tied at 150mm c/c; slump cone ready on site.",
        },
    )
    assert prog_res.status_code == 201

    sub_res = await client.post(
        f"/api/v1/milestones/{milestone_id}/submit",
        headers=contractor_headers,
        json={
            "completion_notes": "Raft slab poured and cured for 7 days; requesting inspection.",
        },
    )
    assert sub_res.status_code == 201
    assert sub_res.json()["status"] == "work_submitted"

    # 3. Investor CANNOT approve milestone before independent inspection
    premature_ms = await client.post(
        f"/api/v1/milestones/{milestone_id}/approve",
        headers=inv_headers,
        json={"approval_notes": "Trying to skip inspection"},
    )
    assert premature_ms.status_code == 409
    assert premature_ms.json()["error"]["code"] == "INDEPENDENT_INSPECTION_APPROVAL_REQUIRED"

    # 4. HARD CONFLICT-OF-INTEREST BLOCK: Contractor cannot inspect their own milestone
    coi_attempt = await client.post(
        f"/api/v1/milestones/{milestone_id}/inspections",
        headers=inv_headers,
        json={
            "inspector_user_id": contractor_uid,
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "recorded_location_text": "Plot 44 Guzape District, Abuja",
        },
    )
    assert coi_attempt.status_code == 409
    assert coi_attempt.json()["error"]["code"] == "CONFLICT_OF_INTEREST_DETECTED"

    async with session_factory() as session:
        coi_logs = (
            await session.scalars(
                select(AuditLog).where(
                    AuditLog.action == "inspections.conflict_of_interest_blocked"
                )
            )
        ).all()
        assert len(coi_logs) == 1

    # 5. Schedule unconflicted Independent Inspector (Round 1)
    insp1_res = await client.post(
        f"/api/v1/milestones/{milestone_id}/inspections",
        headers=inv_headers,
        json={
            "inspector_user_id": inspector_uid,
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "recorded_location_text": "Plot 44 Guzape District, Abuja",
        },
    )
    assert insp1_res.status_code == 201
    insp1_id = insp1_res.json()["inspection_id"]

    # Cannot mark 'approved' when an unresolved major defect is present
    illegal_pass = await client.post(
        f"/api/v1/inspections/{insp1_id}/report",
        headers=inspector_headers,
        json={
            "overall_outcome": "approved",
            "executive_summary": "Honeycombing observed on east edge beam.",
            "findings": [
                {
                    "item_category": "Concrete Compaction",
                    "severity": "major_defect",
                    "defect_description": "Exposed rebar and honeycombing along 2.4m of east beam.",
                    "corrective_action_required": "Non-shrink structural grout repair + rebound hammer test.",
                    "is_resolved": False,
                }
            ],
        },
    )
    assert illegal_pass.status_code == 400
    assert illegal_pass.json()["error"]["code"] == "UNRESOLVED_MAJOR_DEFECTS_PREVENT_APPROVAL"

    # Submit Round 1 rejection with gps_consented=False (verifying GPS coordinates are stripped)
    rep1_reject = await client.post(
        f"/api/v1/inspections/{insp1_id}/report",
        headers=inspector_headers,
        json={
            "overall_outcome": "reinspection_required",
            "executive_summary": "East edge beam honeycombing requires structural grouting before sign-off.",
            "recommendations": "Remediate with Sika non-shrink grout and schedule reinspection.",
            "gps_consented": False,
            "gps_latitude": "9.021500",
            "gps_longitude": "7.508200",
            "findings": [
                {
                    "item_category": "Concrete Compaction",
                    "severity": "major_defect",
                    "defect_description": "Exposed rebar and honeycombing along 2.4m of east beam.",
                    "corrective_action_required": "Non-shrink structural grout repair.",
                    "is_resolved": False,
                }
            ],
        },
    )
    assert rep1_reject.status_code == 200
    assert rep1_reject.json()["gps_latitude"] is None
    assert rep1_reject.json()["gps_longitude"] is None

    # 6. Contractor remediates & resubmits (Submission #2) -> Schedule Reinspection Round 2 -> Pass!
    sub2 = await client.post(
        f"/api/v1/milestones/{milestone_id}/submit",
        headers=contractor_headers,
        json={
            "completion_notes": "East beam repaired with structural non-shrink grout and cured.",
        },
    )
    assert sub2.status_code == 201
    assert len(sub2.json()["submissions"]) == 2

    insp2_res = await client.post(
        f"/api/v1/inspections/{insp1_id}/reinspections",
        headers=inv_headers,
        json={
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        },
    )
    assert insp2_res.status_code == 201
    assert insp2_res.json()["inspection_round"] == 2
    assert insp2_res.json()["parent_inspection_id"] == insp1_id
    insp2_id = insp2_res.json()["inspection_id"]

    rep2_pass = await client.post(
        f"/api/v1/inspections/{insp2_id}/report",
        headers=inspector_headers,
        json={
            "overall_outcome": "approved",
            "executive_summary": "Grout remediation verified; Schmidt hammer readings exceed 32 MPa.",
            "recommendations": "Cleared to proceed to ground-floor columns.",
            "gps_consented": True,
            "gps_latitude": "9.021500",
            "gps_longitude": "7.508200",
            "findings": [
                {
                    "item_category": "Concrete Compaction",
                    "severity": "major_defect",
                    "defect_description": "Prior east beam honeycombing remediated and tested.",
                    "is_resolved": True,
                }
            ],
        },
    )
    assert rep2_pass.status_code == 200
    assert rep2_pass.json()["gps_latitude"] == "9.021500"

    # 7. Owning Investor now approves Milestone #1 cleanly!
    ms_approved = await client.post(
        f"/api/v1/milestones/{milestone_id}/approve",
        headers=inv_headers,
        json={"approval_notes": "Approved following Round 2 independent COREN inspection report."},
    )
    assert ms_approved.status_code == 200
    assert ms_approved.json()["status"] == "investor_approved"
