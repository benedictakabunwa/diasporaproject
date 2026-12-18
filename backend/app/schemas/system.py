"""Pydantic v2 response schemas for Phase 1 health and platform info endpoints."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str


class ReadinessResponse(BaseModel):
    status: str
    database: str
    redis: str
    live_payments_enabled: bool


class SystemInfoResponse(BaseModel):
    platform: str
    abbreviation: str
    tagline: str
    version: str
    environment: str
    initial_operating_country: str
    default_currency: str
    payment_provider_mode: str
    live_payments_enabled: bool
    supported_roles_count: int


class RoleInfoItem(BaseModel):
    slug: str
    is_read_only: bool
