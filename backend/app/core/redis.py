"""Redis client lifecycle and health probe."""

from __future__ import annotations

import redis.asyncio as aioredis

from app.core.config import get_settings

_redis_client: aioredis.Redis | None = None


def get_redis_client() -> aioredis.Redis:
    """Return shared async Redis connection pool."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2.0,
        )
    return _redis_client


async def check_redis_health() -> tuple[bool, str]:
    """Ping Redis broker/cache and return status without leaking credentials."""
    try:
        client = get_redis_client()
        pong = await client.ping()
        return (True, "connected") if pong else (False, "no_pong")
    except Exception as exc:  # noqa: BLE001
        return False, f"unavailable ({exc.__class__.__name__})"


async def close_redis_client() -> None:
    """Gracefully close async Redis pool on shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
