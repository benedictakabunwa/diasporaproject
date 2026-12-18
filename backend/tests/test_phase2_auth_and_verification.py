"""Comprehensive Phase 2 backend tests: Auth, MFA, Lockout, Refresh Replay, RBAC, Family Observer, KYC & Verification."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

import pyotp
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db_session
from app.core.roles import SystemRole
from app.core.security import hash_password
from app.main import create_application
from app.models import AuditLog, Base, Role, User, UserProfile, UserRole
from app.services.seed_foundation import seed_phase1_foundation


@pytest.fixture
async def phase2_client() -> AsyncGenerator[tuple[AsyncClient, async_sessionmaker[AsyncSession]], None]:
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


@pytest.mark.asyncio
async def test_registration_otp_verification_mfa_and_refresh_replay(
    phase2_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = phase2_client

    # 1. Block self-registration into administrative roles
    bad_reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@example.com",
            "password": "StrongPassword#2026",
            "first_name": "Bad",
            "last_name": "Actor",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "professional",
            "professional_capabilities": ["super_administrator"],
        },
    )
    assert bad_reg.status_code == 403
    assert bad_reg.json()["error"]["code"] == "FORBIDDEN_ROLE_SELECTION"

    # 2. Valid Diaspora Investor registration
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "ada.obi@example.com",
            "phone_number": "+447700900123",
            "password": "AdaSecurePassword!2026",
            "first_name": "Ada",
            "last_name": "Obi",
            "country_of_residence_iso": "GB",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    assert reg_res.status_code == 201
    reg_body = reg_res.json()
    assert reg_body["assigned_roles"] == ["investor"]
    assert reg_body["is_email_verified"] is False
    email_otp = reg_body["sandbox_otp_preview"]["email_otp"]
    phone_otp = reg_body["sandbox_otp_preview"]["phone_otp"]

    # 3. Login and verify Email + Phone OTPs
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "ada.obi@example.com", "password": "AdaSecurePassword!2026"},
    )
    assert login_res.status_code == 200
    tokens = login_res.json()
    access = tokens["access_token"]
    refresh_1 = tokens["refresh_token"]
    auth_headers = {"Authorization": f"Bearer {access}"}

    email_ver = await client.post(
        "/api/v1/auth/verify-email/confirm", json={"code": email_otp}, headers=auth_headers
    )
    assert email_ver.status_code == 200 and email_ver.json()["is_email_verified"] is True

    phone_ver = await client.post(
        "/api/v1/auth/verify-phone/confirm", json={"code": phone_otp}, headers=auth_headers
    )
    assert phone_ver.status_code == 200 and phone_ver.json()["is_phone_verified"] is True

    # 4. Refresh token rotation + replay theft detection
    rot_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot_res.status_code == 200
    refresh_2 = rot_res.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Replaying refresh_1 must revoke the entire token family (invalidating refresh_2 as well)
    replay_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay_res.status_code == 401
    assert replay_res.json()["error"]["code"] == "REFRESH_TOKEN_REUSE_DETECTED"

    family_revoked_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert family_revoked_res.status_code == 401

    # 5. Enroll & activate TOTP MFA, then test MFA login + step-up confirmation
    setup_res = await client.post("/api/v1/auth/mfa/setup", headers=auth_headers)
    assert setup_res.status_code == 200
    secret = setup_res.json()["manual_entry_key"]
    totp = pyotp.TOTP(secret)

    act_res = await client.post(
        "/api/v1/auth/mfa/activate", json={"totp_code": totp.now()}, headers=auth_headers
    )
    assert act_res.status_code == 200 and act_res.json()["mfa_enabled"] is True

    mfa_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ada.obi@example.com", "password": "AdaSecurePassword!2026"},
    )
    assert mfa_login.status_code == 200
    assert mfa_login.json()["mfa_required"] is True
    challenge = mfa_login.json()["mfa_challenge_token"]

    mfa_complete = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge, "totp_code": totp.now()},
    )
    assert mfa_complete.status_code == 200
    assert mfa_complete.json()["access_token"] is not None

    step_up = await client.post(
        "/api/v1/auth/step-up",
        json={"totp_code": totp.now()},
        headers={"Authorization": f"Bearer {mfa_complete.json()['access_token']}"},
    )
    assert step_up.status_code == 200
    assert step_up.json()["step_up_token"]


@pytest.mark.asyncio
async def test_brute_force_lockout_and_password_reset(
    phase2_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = phase2_client

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "lockout.user@example.com",
            "password": "InitialPassword!2026",
            "first_name": "Chidi",
            "last_name": "Nwosu",
            "country_of_residence_iso": "US",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )

    for _ in range(5):
        fail_res = await client.post(
            "/api/v1/auth/login",
            json={"email": "lockout.user@example.com", "password": "WrongPassword!111"},
        )
        assert fail_res.status_code == 401

    locked_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "lockout.user@example.com", "password": "InitialPassword!2026"},
    )
    assert locked_res.status_code == 423
    assert locked_res.json()["error"]["code"] == "ACCOUNT_TEMPORARILY_LOCKED"

    # Password reset clears lockout and updates credentials
    reset_req = await client.post(
        "/api/v1/auth/password-reset/request", json={"email": "lockout.user@example.com"}
    )
    assert reset_req.status_code == 200
    reset_code = reset_req.json()["sandbox_reset_code"]

    reset_confirm = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "email": "lockout.user@example.com",
            "reset_code": reset_code,
            "new_password": "RecoveredPassword#2026",
        },
    )
    assert reset_confirm.status_code == 200

    unlocked_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "lockout.user@example.com", "password": "RecoveredPassword#2026"},
    )
    assert unlocked_login.status_code == 200


@pytest.mark.asyncio
async def test_family_observer_strict_backend_read_only_enforcement(
    phase2_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase2_client

    # Register Investor
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor.owner@example.com",
            "password": "OwnerPassword!2026",
            "first_name": "Kunle",
            "last_name": "Adeyemi",
            "country_of_residence_iso": "CA",
            "nationality_iso": "NG",
            "account_type": "investor",
        },
    )
    inv_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "investor.owner@example.com", "password": "OwnerPassword!2026"},
    )
    inv_headers = {"Authorization": f"Bearer {inv_login.json()['access_token']}"}

    # Create a dedicated Family Observer user without global write roles
    async with session_factory() as session:
        obs_user = User(
            email="uncle.lagos@example.com",
            password_hash=hash_password("ObserverPassword!2026"),
        )
        session.add(obs_user)
        await session.flush()
        session.add(
            UserProfile(
                user_id=obs_user.id,
                first_name="Tunde",
                last_name="Adeyemi",
                country_of_residence_iso="NG",
                nationality_iso="NG",
            )
        )
        await session.commit()

    project_id = str(uuid.uuid4())
    grant_res = await client.post(
        "/api/v1/users/observers/grant",
        json={"observer_email": "uncle.lagos@example.com", "scope_project_id": project_id},
        headers=inv_headers,
    )
    assert grant_res.status_code == 201
    assert grant_res.json()["is_read_only"] is True
    assert grant_res.json()["can_approve_payments"] is False

    obs_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "uncle.lagos@example.com", "password": "ObserverPassword!2026"},
    )
    obs_headers = {"Authorization": f"Bearer {obs_login.json()['access_token']}"}

    # Read-only GET succeeds and flags `is_read_only_observer=True`
    me_res = await client.get("/api/v1/users/me", headers=obs_headers)
    assert me_res.status_code == 200
    assert me_res.json()["is_read_only_observer"] is True
    assert me_res.json()["project_scoped_roles"][0]["scope_project_id"] == project_id

    # Mutating endpoints are blocked at the backend API layer with 403 FAMILY_OBSERVER_READ_ONLY
    patch_res = await client.patch(
        "/api/v1/users/me", json={"first_name": "Unauthorized"}, headers=obs_headers
    )
    assert patch_res.status_code == 403
    assert patch_res.json()["error"]["code"] == "FAMILY_OBSERVER_READ_ONLY"


@pytest.mark.asyncio
async def test_professional_onboarding_never_auto_verifies_until_officer_review(
    phase2_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = phase2_client

    # 1. Register Structural Engineer + Project Manager (multi-capability professional)
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "engr.bello@example.com",
            "password": "EngineerPassword!2026",
            "first_name": "Ibrahim",
            "last_name": "Bello",
            "country_of_residence_iso": "NG",
            "nationality_iso": "NG",
            "account_type": "professional",
            "professional_capabilities": ["engineer", "project_manager"],
        },
    )
    prof_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "engr.bello@example.com", "password": "EngineerPassword!2026"},
    )
    prof_headers = {"Authorization": f"Bearer {prof_login.json()['access_token']}"}

    # 2. Submit onboarding with COREN licence & qualification
    onb_res = await client.post(
        "/api/v1/professionals/onboarding",
        headers=prof_headers,
        json={
            "business_name": "Bello Structural Partners Ltd",
            "business_registration_number": "RC-1948201",
            "headline": "COREN Registered Structural Engineer & Project Manager",
            "bio": "14 years delivering residential duplexes and commercial frames across Lagos and Abuja.",
            "years_of_experience": 14,
            "service_country_iso": "NG",
            "service_states": ["LA", "FC"],
            "service_categories": ["structural_engineering", "project_management"],
            "qualifications": [
                {
                    "institution": "University of Lagos",
                    "qualification_title": "B.Sc. Civil & Structural Engineering",
                    "graduation_year": 2011,
                }
            ],
            "licences": [
                {
                    "regulatory_body": "COREN",
                    "association_name": "Nigerian Society of Engineers (NSE)",
                    "licence_number": "R.44821",
                    "expiry_date": "2027-12-31",
                }
            ],
            "portfolio_entries": [
                {
                    "project_title": "4-Unit Terrace Duplex, Ikoyi",
                    "location": "Lagos",
                    "completion_year": 2024,
                    "summary": "Full structural design and supervision.",
                }
            ],
        },
    )
    assert onb_res.status_code == 201
    onb_body = onb_res.json()
    assert onb_body["verification_status"] == "submitted"
    assert onb_body["is_verified_badge_active"] is False
    ver_request_id = onb_body["verification_request_id"]

    # 3. Unverified professional MUST NOT appear in the public verified directory
    dir_before = await client.get("/api/v1/professionals/directory")
    assert dir_before.status_code == 200
    assert dir_before.json() == []

    # 4. Professional cannot access Verification Officer endpoints
    forbidden_admin = await client.get("/api/v1/admin/verifications", headers=prof_headers)
    assert forbidden_admin.status_code == 403

    # 5. Seed a dedicated Verification Officer account
    async with session_factory() as session:
        officer_role = await session.scalar(
            select(Role).where(Role.slug == SystemRole.VERIFICATION_OFFICER.value)
        )
        assert officer_role is not None
        officer = User(
            email="officer.verify@dph.example",
            password_hash=hash_password("OfficerSecure!2026"),
            is_email_verified=True,
        )
        session.add(officer)
        await session.flush()
        session.add(
            UserProfile(
                user_id=officer.id,
                first_name="Ngozi",
                last_name="Eze",
                country_of_residence_iso="NG",
                nationality_iso="NG",
            )
        )
        session.add(UserRole(user_id=officer.id, role_id=officer_role.id))
        await session.commit()

    off_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "officer.verify@dph.example", "password": "OfficerSecure!2026"},
    )
    off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

    queue_res = await client.get("/api/v1/admin/verifications?status=submitted", headers=off_headers)
    assert queue_res.status_code == 200
    assert len(queue_res.json()) == 1

    # 6. Officer transitions status: submitted -> under_review -> verified
    review_step = await client.post(
        f"/api/v1/admin/verifications/{ver_request_id}/decision",
        headers=off_headers,
        json={
            "decision_status": "under_review",
            "review_notes": "Cross-checking COREN R.44821 register entry and CAC RC-1948201.",
        },
    )
    assert review_step.status_code == 200
    assert review_step.json()["status"] == "under_review"

    approve_step = await client.post(
        f"/api/v1/admin/verifications/{ver_request_id}/decision",
        headers=off_headers,
        json={
            "decision_status": "verified",
            "review_notes": "COREN practising licence and CAC certificate independently confirmed.",
        },
    )
    assert approve_step.status_code == 200
    assert approve_step.json()["status"] == "verified"

    # 7. Professional now holds active verified badge and appears in directory
    dir_after = await client.get(
        "/api/v1/professionals/directory?category=structural_engineering&state_code=LA"
    )
    assert dir_after.status_code == 200
    assert len(dir_after.json()) == 1
    assert dir_after.json()[0]["is_verified_badge_active"] is True
    assert dir_after.json()[0]["licences"][0]["verification_status"] == "verified"

    # 8. Verify chronological verification history & immutable audit trail entries
    hist_res = await client.get("/api/v1/users/me/verification-history", headers=prof_headers)
    assert hist_res.status_code == 200
    transitions = [r["to_status"] for r in hist_res.json()[0]["records"]]
    assert transitions == ["submitted", "under_review", "verified"]

    async with session_factory() as session:
        audits = (await session.scalars(select(AuditLog))).all()
        actions = {a.action for a in audits}
        assert "professionals.onboarding_submitted" in actions
        assert "verification.decision_recorded" in actions
