"""Shared pytest fixtures for test isolation."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.core.middleware import reset_rate_limiter


@pytest.fixture(autouse=True)
def _reset_rate_limits_between_tests() -> None:
    """Reset in-memory rate-limit counters and allow multi-user test logins."""
    reset_rate_limiter()
    settings = get_settings()
    orig_auth = settings.RATE_LIMIT_AUTH_PER_MINUTE
    orig_default = settings.RATE_LIMIT_DEFAULT_PER_MINUTE
    settings.RATE_LIMIT_AUTH_PER_MINUTE = 200
    settings.RATE_LIMIT_DEFAULT_PER_MINUTE = 1000
    yield
    settings.RATE_LIMIT_AUTH_PER_MINUTE = orig_auth
    settings.RATE_LIMIT_DEFAULT_PER_MINUTE = orig_default
    reset_rate_limiter()
