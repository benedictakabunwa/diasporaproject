"""Request correlation ID, OWASP HTTP security headers, and API rate-limiting middleware."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections import defaultdict, deque

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import get_settings
from app.core.redis import get_redis_client


class _InMemoryWindowLimiter:
    """Fallback sliding-window rate limiter used when Redis is unavailable."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def hit(self, key: str, *, limit: int, window_seconds: int = 60) -> tuple[bool, int, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        async with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                return False, 0, retry_after
            q.append(now)
            remaining = max(0, limit - len(q))
            return True, remaining, 0

    def reset(self) -> None:
        self._buckets.clear()


_memory_limiter = _InMemoryWindowLimiter()
_redis_backoff_until: float = 0.0


def reset_rate_limiter() -> None:
    """Clear in-memory rate-limit counters (used in automated tests)."""
    _memory_limiter.reset()


def _classify_route(path: str) -> tuple[str, int] | None:
    """Return (bucket_name, per_minute_limit) or None if route is exempt."""
    settings = get_settings()
    if path.startswith(f"{settings.API_V1_PREFIX}/health"):
        return None
    if "/auth/" in path:
        return "auth", settings.RATE_LIMIT_AUTH_PER_MINUTE
    if "/payments/" in path or path.endswith("/payment-instructions") or "/finance/" in path:
        return "finance", settings.RATE_LIMIT_PAYMENT_PER_MINUTE
    return "default", settings.RATE_LIMIT_DEFAULT_PER_MINUTE


async def _check_rate_limit(key: str, *, limit: int, window_seconds: int = 60) -> tuple[bool, int, int]:
    """Use Redis INCR+EXPIRE when reachable; fall back cleanly to in-memory window."""
    global _redis_backoff_until
    now = time.monotonic()
    if now < _redis_backoff_until:
        return await _memory_limiter.hit(key, limit=limit, window_seconds=window_seconds)
    try:
        redis = get_redis_client()
        pipe = redis.pipeline()
        pipe.incr(key)
        pipe.ttl(key)
        count, ttl = await asyncio.wait_for(pipe.execute(), timeout=0.25)
        if int(count) == 1 or int(ttl) < 0:
            await asyncio.wait_for(redis.expire(key, window_seconds), timeout=0.25)
            ttl = window_seconds
        if int(count) > limit:
            return False, 0, max(1, int(ttl))
        return True, max(0, limit - int(count)), 0
    except Exception:  # noqa: BLE001
        _redis_backoff_until = time.monotonic() + 30.0
        return await _memory_limiter.hit(key, limit=limit, window_seconds=window_seconds)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforce per-client sliding-window rate limits with standard DPH 429 error envelopes."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()
        if not settings.RATE_LIMIT_ENABLED or request.method == "OPTIONS":
            return await call_next(request)

        bucket_info = _classify_route(request.url.path)
        if bucket_info is None:
            return await call_next(request)

        bucket, limit = bucket_info
        client_ip = request.client.host if request.client else "unknown"
        window_key = f"dph:rl:{bucket}:{client_ip}"

        allowed, remaining, retry_after = await _check_rate_limit(window_key, limit=limit)
        if not allowed:
            request_id = getattr(request.state, "request_id", None) or request.headers.get(
                "X-Request-ID", f"req_{uuid.uuid4().hex[:16]}"
            )
            return JSONResponse(
                status_code=429,
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-Request-ID": request_id,
                },
                content={
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests. Please wait before retrying.",
                        "request_id": request_id,
                        "details": {"bucket": bucket, "retry_after_seconds": retry_after},
                    }
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response


class RequestContextAndSecurityMiddleware(BaseHTTPMiddleware):
    """Attach X-Request-ID and mandatory security headers to every API response."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming_id = request.headers.get("X-Request-ID")
        request_id = incoming_id if incoming_id else f"req_{uuid.uuid4().hex[:16]}"
        request.state.request_id = request_id

        response = await call_next(request)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store"
        return response
