"""Notification persistence and replaceable multi-channel dispatch service (Section 12)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.kyc_and_notifications import get_notification_adapter
from app.models.communication import Notification, NotificationChannel
from app.models.identity import User


async def emit_user_notification(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    category: str,
    title: str,
    body: str,
    project_id: uuid.UUID | None = None,
    action_url: str | None = None,
    channels: list[str] | None = None,
) -> Notification:
    """Persist an in-app notification and dispatch via the configured NotificationProviderAdapter."""
    requested_channels = channels or [
        NotificationChannel.IN_APP.value,
        NotificationChannel.EMAIL.value,
        NotificationChannel.PUSH.value,
    ]
    adapter = get_notification_adapter()

    user = await session.scalar(select(User).where(User.id == user_id))
    dispatched: list[str] = []

    for ch in requested_channels:
        if ch == NotificationChannel.IN_APP.value:
            dispatched.append(ch)
            continue
        if ch in {
            NotificationChannel.EMAIL.value,
            NotificationChannel.PUSH.value,
            NotificationChannel.SMS.value,
        }:
            recipient = (
                user.email
                if (ch == NotificationChannel.EMAIL.value and user is not None)
                else (user.phone_number if (ch == NotificationChannel.SMS.value and user and user.phone_number) else str(user_id))
            )
            await adapter.send_notification(
                channel=ch,
                recipient=recipient,
                subject=title,
                body=body,
            )
            dispatched.append(ch)

    notif = Notification(
        user_id=user_id,
        project_id=project_id,
        category=category,
        title=title.strip(),
        body=body.strip(),
        action_url=action_url,
        channels_dispatched=dispatched,
        delivery_status="sandbox_dispatched" if adapter.is_sandbox else "dispatched",
        is_sandbox=adapter.is_sandbox,
        is_read=False,
    )
    session.add(notif)
    await session.flush()
    return notif
