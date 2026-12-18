"""Automated Phase 1 backend test suite verifying config, security, seeding, and API endpoints."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.logging import REDACTED_VALUE, redact_sensitive_data
from app.core.roles import SystemRole
from app.main import create_application
from app.models import Base, Country, CountryConfiguration, Role, State, SystemSetting
from app.services.seed_foundation import seed_phase1_foundation


@pytest.mark.asyncio
async def test_liveness_and_security_headers() -> None:
    app = create_application()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/health", headers={"X-Request-ID": "req_phase1_test"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == "0.1.0"
    assert response.headers["X-Request-ID"] == "req_phase1_test"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


@pytest.mark.asyncio
async def test_system_governance_info_and_18_roles() -> None:
    app = create_application()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        info_res = await client.get("/api/v1/system/info")
        roles_res = await client.get("/api/v1/system/roles")

    assert info_res.status_code == 200
    info = info_res.json()
    assert info["platform"] == "Diaspora Project Hub"
    assert info["abbreviation"] == "DPH"
    assert info["initial_operating_country"] == "NG"
    assert info["default_currency"] == "NGN"
    assert info["live_payments_enabled"] is False
    assert info["supported_roles_count"] == 18

    assert roles_res.status_code == 200
    roles = {item["slug"]: item["is_read_only"] for item in roles_res.json()}
    assert len(roles) == 18
    assert roles[SystemRole.FAMILY_OBSERVER.value] is True
    assert roles[SystemRole.INVESTOR.value] is False
    assert roles[SystemRole.INDEPENDENT_INSPECTOR.value] is False


@pytest.mark.asyncio
async def test_standard_error_envelope_on_404() -> None:
    app = create_application()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/non-existent-route")

    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "HTTP_404"
    assert body["error"]["request_id"].startswith("req_")


def test_live_payments_blocked_in_dev_and_test() -> None:
    with pytest.raises(ValueError, match="LIVE_PAYMENTS_ENABLED"):
        Settings(ENVIRONMENT="development", LIVE_PAYMENTS_ENABLED=True)

    with pytest.raises(ValueError, match="LIVE_PAYMENTS_ENABLED"):
        Settings(ENVIRONMENT="test", LIVE_PAYMENTS_ENABLED=True)


def test_pii_and_secret_log_redaction() -> None:
    raw = {
        "email": "investor@example.com",
        "password": "SuperSecretPassword123!",
        "nested": {
            "access_token": "eyJhbGciOi...",
            "bvn": "22233344455",
            "account_number": "0123456789",
            "project_title": "Lekki Duplex Phase 1",
        },
    }
    cleaned = redact_sensitive_data(raw)
    assert cleaned["email"] == "investor@example.com"
    assert cleaned["password"] == REDACTED_VALUE
    assert cleaned["nested"]["access_token"] == REDACTED_VALUE
    assert cleaned["nested"]["bvn"] == REDACTED_VALUE
    assert cleaned["nested"]["account_number"] == REDACTED_VALUE
    assert cleaned["nested"]["project_title"] == "Lekki Duplex Phase 1"


@pytest.mark.asyncio
async def test_foundational_models_and_idempotent_nigeria_seeding() -> None:
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        first_run = await seed_phase1_foundation(session)
        assert first_run["roles_created"] == 18
        assert first_run["countries_created"] == 1

        # Verify idempotency on second invocation
        second_run = await seed_phase1_foundation(session)
        assert second_run["roles_created"] == 0
        assert second_run["countries_created"] == 0

        ng = await session.scalar(select(Country).where(Country.iso_code == "NG"))
        assert ng is not None
        assert ng.default_currency == "NGN"
        assert ng.is_active is True

        ng_cfg = await session.scalar(
            select(CountryConfiguration).where(CountryConfiguration.country_id == ng.id)
        )
        assert ng_cfg is not None
        assert "NGN" in ng_cfg.supported_currencies
        licensing_codes = {b["code"] for b in ng_cfg.professional_licensing_bodies}
        assert {"NBA", "SURCON", "ARCON", "COREN", "NIQS"}.issubset(licensing_codes)

        states = (await session.scalars(select(State).where(State.country_id == ng.id))).all()
        assert len(states) >= 10

        observer_role = await session.scalar(
            select(Role).where(Role.slug == SystemRole.FAMILY_OBSERVER.value)
        )
        assert observer_role is not None
        assert observer_role.is_read_only is True

        live_setting = await session.scalar(
            select(SystemSetting).where(SystemSetting.key == "live_payments_enabled")
        )
        assert live_setting is not None
        assert live_setting.value["enabled"] is False

    await test_engine.dispose()
