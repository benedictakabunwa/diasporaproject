"""Centralized append-only audit log writer for security and governance events."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import redact_sensitive_data
from app.models.foundation import AuditLog


async def record_audit_event(
    session: AsyncSession,
    *,
    action: str,
    resource_type: str,
    resource_id: str,
    actor_user_id: uuid.UUID | None = None,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    """Append an immutable, PII-scrubbed audit trail record within the active DB transaction."""
    ip_address: str | None = None
    user_agent: str | None = None
    request_id: str | None = None

    if request is not None:
        ip_address = request.client.host if request.client else None
        user_agent = request.headers.get("User-Agent", "")[:255] or None
        request_id = getattr(request.state, "request_id", None)

    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        old_values=redact_sensitive_data(old_values) if old_values is not None else None,
        new_values=redact_sensitive_data(new_values) if new_values is not None else None,
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
    )
    session.add(entry)
    return entry
