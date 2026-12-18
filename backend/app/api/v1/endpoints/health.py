"""Health, readiness, and platform governance metadata endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.redis import check_redis_health
from app.core.roles import READ_ONLY_ROLES, SystemRole
from app.schemas.system import (
    HealthResponse,
    ReadinessResponse,
    RoleInfoItem,
    SystemInfoResponse,
)

router = APIRouter(tags=["System & Health"])


@router.get("/health", response_model=HealthResponse, summary="Liveness probe")
async def liveness_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
    )


@router.get("/health/ready", response_model=ReadinessResponse, summary="Readiness probe")
async def readiness_check() -> ReadinessResponse:
    settings = get_settings()
    db_ok, db_detail = await check_database_health()
    redis_ok, redis_detail = await check_redis_health()
    overall = "ready" if (db_ok and redis_ok) else "degraded"
    return ReadinessResponse(
        status=overall,
        database=db_detail,
        redis=redis_detail,
        live_payments_enabled=settings.LIVE_PAYMENTS_ENABLED,
    )


@router.get("/system/info", response_model=SystemInfoResponse, summary="Platform governance summary")
async def system_info() -> SystemInfoResponse:
    settings = get_settings()
    return SystemInfoResponse(
        platform="Diaspora Project Hub",
        abbreviation="DPH",
        tagline="Your Money. Your Project. Your Control.",
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        initial_operating_country=settings.DEFAULT_COUNTRY_ISO,
        default_currency=settings.DEFAULT_CURRENCY_CODE,
        payment_provider_mode=settings.PAYMENT_PROVIDER_MODE,
        live_payments_enabled=settings.LIVE_PAYMENTS_ENABLED,
        supported_roles_count=len(SystemRole),
    )


@router.get(
    "/system/roles",
    response_model=list[RoleInfoItem],
    summary="List canonical RBAC roles and read-only enforcement flags",
)
async def list_canonical_roles() -> list[RoleInfoItem]:
    return [
        RoleInfoItem(slug=role.value, is_read_only=(role in READ_ONLY_ROLES))
        for role in SystemRole
    ]
