"""Core configuration and environment settings for Diaspora Project Hub."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application Identity
    APP_NAME: str = "Diaspora Project Hub API"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"

    # Geographic & Currency Defaults (Nigeria Initial Operating Market)
    DEFAULT_COUNTRY_ISO: str = "NG"
    DEFAULT_CURRENCY_CODE: str = "NGN"

    # Regulatory & Financial Guardrails
    # Live fund handling MUST NOT be activated until licensed bank partnership,
    # legal review, security audit, and integration sign-off are completed.
    LIVE_PAYMENTS_ENABLED: bool = False
    PAYMENT_PROVIDER_MODE: Literal["sandbox", "licensed_partner"] = "sandbox"
    KYC_PROVIDER_MODE: Literal["sandbox", "manual_review", "external_provider"] = "sandbox"
    NOTIFICATION_PROVIDER_MODE: Literal["sandbox", "external_provider"] = "sandbox"
    AI_PROVIDER_MODE: Literal["stub", "external_provider"] = "stub"

    # Database (PostgreSQL 18 primary; async SQLite supported strictly in unit test isolation)
    DATABASE_URL: str = "postgresql+asyncpg://dph_user:dph_local_dev_pw@127.0.0.1:5432/dph_core"
    DATABASE_SYNC_URL: str = "postgresql+psycopg://dph_user:dph_local_dev_pw@127.0.0.1:5432/dph_core"
    DB_ECHO: bool = False

    # Redis & Celery Background Processing
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    CELERY_BROKER_URL: str = "redis://127.0.0.1:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://127.0.0.1:6379/2"
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # Security & Authentication
    JWT_ALGORITHM: str = "HS256"
    JWT_SECRET_KEY: str = Field(
        default="dev-only-insecure-change-in-env-minimum-32-bytes-long-key",
        min_length=32,
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT_PER_MINUTE: int = 120
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20
    RATE_LIMIT_PAYMENT_PER_MINUTE: int = 30
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
    ]

    # Private Document Storage Vault (Zero public bucket URLs allowed)
    STORAGE_BACKEND: Literal["local_private", "s3_private"] = "local_private"
    S3_ENDPOINT_URL: str | None = None
    S3_PRIVATE_BUCKET: str = "dph-private-vault"
    S3_REGION: str = "af-south-1"
    PRESIGNED_URL_EXPIRY_SECONDS: int = Field(default=180, ge=30, le=900)

    @field_validator("LIVE_PAYMENTS_ENABLED")
    @classmethod
    def prevent_accidental_live_payments_in_dev(cls, v: bool, info) -> bool:
        env = info.data.get("ENVIRONMENT", "development")
        if v and env in {"development", "test"}:
            raise ValueError(
                "LIVE_PAYMENTS_ENABLED cannot be True in development or test environments."
            )
        return v


@lru_cache
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
