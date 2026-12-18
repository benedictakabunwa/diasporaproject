"""Notification Centre & Scoped Administrative Announcements API (Section 12)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, get_current_principal, require_any_role
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.models.communication import (
    Announcement,
    Notification,
    NotificationCategory,
    NotificationChannel,
)
from app.models.identity import User, UserProfile
from app.services.audit_service import record_audit_event
from app.services.notification_service import emit_user_notification

router = APIRouter(tags=["Notification Centre & Announcements"])


class NotificationDto(BaseModel):
    notification_id: str
    project_id: str | None
    category: str
    title: str
    body: str
    action_url: str | None
    channels_dispatched: list[str]
    delivery_status: str
    is_sandbox: bool
    is_read: bool
    read_at: str | None
    created_at: str


class UnreadCountDto(BaseModel):
    unread_count: int


class CreateAnnouncementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=4, max_length=200)
    body: str = Field(min_length=10, max_length=4000)
    target_country_iso: str | None = Field(default=None, min_length=2, max_length=2)
    target_role_slug: str | None = Field(default=None, max_length=48)
    severity: str = Field(default="info", pattern="^(info|warning|critical)$")
    broadcast_to_users: bool = True


class AnnouncementDto(BaseModel):
    announcement_id: str
    target_country_iso: str | None
    target_role_slug: str | None
    title: str
    body: str
    severity: str
    is_active: bool
    published_at: str


def _serialize_notification(n: Notification) -> NotificationDto:
    return NotificationDto(
        notification_id=str(n.id),
        project_id=str(n.project_id) if n.project_id else None,
        category=n.category,
        title=n.title,
        body=n.body,
        action_url=n.action_url,
        channels_dispatched=list(n.channels_dispatched or []),
        delivery_status=n.delivery_status,
        is_sandbox=n.is_sandbox,
        is_read=n.is_read,
        read_at=n.read_at.isoformat() if n.read_at else None,
        created_at=n.created_at.isoformat(),
    )


@router.get(
    "/notifications",
    response_model=list[NotificationDto],
    summary="List notifications for the authenticated user",
)
async def list_my_notifications(
    unread_only: bool = Query(default=False),
    category: str | None = Query(default=None),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[NotificationDto]:
    stmt = select(Notification).where(Notification.user_id == principal.user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    if category:
        stmt = stmt.where(Notification.category == category)
    items = (await session.scalars(stmt.order_by(Notification.created_at.desc()))).all()
    return [_serialize_notification(n) for n in items]


@router.get(
    "/notifications/unread-count",
    response_model=UnreadCountDto,
    summary="Return unread notification count for the authenticated user",
)
async def get_unread_notification_count(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UnreadCountDto:
    count = int(
        (
            await session.scalar(
                select(func.count(Notification.id)).where(
                    Notification.user_id == principal.user.id,
                    Notification.is_read.is_(False),
                )
            )
        )
        or 0
    )
    return UnreadCountDto(unread_count=count)


@router.patch(
    "/notifications/{notification_id}/read",
    response_model=NotificationDto,
    summary="Mark a single notification as read",
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> NotificationDto:
    notif = await session.scalar(
        select(Notification).where(Notification.id == notification_id)
    )
    if notif is None or notif.user_id != principal.user.id:
        raise DPHAppException(
            code="NOTIFICATION_NOT_FOUND",
            message="Notification not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        await session.commit()
    return _serialize_notification(notif)


@router.post(
    "/notifications/read-all",
    response_model=UnreadCountDto,
    summary="Mark all unread notifications for the authenticated user as read",
)
async def mark_all_notifications_read(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UnreadCountDto:
    items = (
        await session.scalars(
            select(Notification).where(
                Notification.user_id == principal.user.id,
                Notification.is_read.is_(False),
            )
        )
    ).all()
    now = datetime.now(timezone.utc)
    for n in items:
        n.is_read = True
        n.read_at = now
    await session.commit()
    return UnreadCountDto(unread_count=0)


@router.get(
    "/announcements",
    response_model=list[AnnouncementDto],
    summary="List active platform or country-scoped administrative announcements",
)
async def list_announcements(
    country_iso: str | None = Query(default=None),
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[AnnouncementDto]:
    stmt = select(Announcement).where(Announcement.is_active.is_(True))
    if country_iso:
        upper = country_iso.upper()
        stmt = stmt.where(
            (Announcement.target_country_iso.is_(None))
            | (Announcement.target_country_iso == upper)
        )
    items = (await session.scalars(stmt.order_by(Announcement.published_at.desc()))).all()
    return [
        AnnouncementDto(
            announcement_id=str(a.id),
            target_country_iso=a.target_country_iso,
            target_role_slug=a.target_role_slug,
            title=a.title,
            body=a.body,
            severity=a.severity,
            is_active=a.is_active,
            published_at=a.published_at.isoformat(),
        )
        for a in items
    ]


@router.post(
    "/admin/announcements",
    response_model=AnnouncementDto,
    status_code=status.HTTP_201_CREATED,
    summary="Publish a scoped platform or country administrative announcement",
)
async def publish_admin_announcement(
    payload: CreateAnnouncementRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.OPERATIONS_MANAGER,
            SystemRole.COMPLIANCE_OFFICER,
            SystemRole.CUSTOMER_SUPPORT,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> AnnouncementDto:
    country = payload.target_country_iso.upper() if payload.target_country_iso else None
    ann = Announcement(
        created_by_user_id=principal.user.id,
        target_country_iso=country,
        target_role_slug=payload.target_role_slug,
        title=payload.title.strip(),
        body=payload.body.strip(),
        severity=payload.severity,
        is_active=True,
        published_at=datetime.now(timezone.utc),
    )
    session.add(ann)
    await session.flush()

    if payload.broadcast_to_users:
        user_stmt = select(User).where(User.deleted_at.is_(None))
        if country:
            user_stmt = user_stmt.join(UserProfile, UserProfile.user_id == User.id).where(
                (UserProfile.country_of_residence_iso == country)
                | (UserProfile.nationality_iso == country)
            )
        target_users = (await session.scalars(user_stmt)).all()
        for u in target_users:
            await emit_user_notification(
                session,
                user_id=u.id,
                category=NotificationCategory.ANNOUNCEMENT.value,
                title=ann.title,
                body=ann.body,
                action_url="/communications",
                channels=[NotificationChannel.IN_APP.value, NotificationChannel.EMAIL.value],
            )

    await record_audit_event(
        session,
        action="announcements.published",
        resource_type="announcement",
        resource_id=str(ann.id),
        actor_user_id=principal.user.id,
        new_values={
            "title": ann.title,
            "target_country_iso": country,
            "severity": ann.severity,
        },
        request=request,
    )
    await session.commit()
    return AnnouncementDto(
        announcement_id=str(ann.id),
        target_country_iso=ann.target_country_iso,
        target_role_slug=ann.target_role_slug,
        title=ann.title,
        body=ann.body,
        severity=ann.severity,
        is_active=ann.is_active,
        published_at=ann.published_at.isoformat(),
    )
