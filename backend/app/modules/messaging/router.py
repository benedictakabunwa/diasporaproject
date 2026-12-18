"""Project-Scoped Conversations & Messaging API (Section 12)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.models.communication import (
    Conversation,
    ConversationType,
    Message,
    NotificationCategory,
)
from app.models.execution import Document, MalwareScanStatus
from app.models.identity import UserProfile
from app.models.projects import AssignmentStatus
from app.modules.projects.access import (
    ADMIN_SLUGS,
    verify_project_read_access,
    verify_project_write_access,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import emit_user_notification

router = APIRouter(tags=["Project Communication & Messaging"])


class CreateConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=200)
    conversation_type: ConversationType = ConversationType.PROJECT_GENERAL


class PostMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str | None = None
    body: str = Field(min_length=1, max_length=4000)
    attachment_document_id: str | None = None


class ConversationDto(BaseModel):
    conversation_id: str
    project_id: str
    conversation_type: str
    title: str
    created_by_user_id: str
    is_archived: bool
    last_message_at: str | None
    created_at: str


class MessageDto(BaseModel):
    message_id: str
    conversation_id: str
    project_id: str
    sender_user_id: str
    sender_name: str
    body: str
    attachment_document_id: str | None
    attachment_file_name: str | None
    is_system_event: bool
    created_at: str


async def _ensure_default_conversation(
    session: AsyncSession, *, project_id: uuid.UUID, actor_user_id: uuid.UUID
) -> Conversation:
    existing = await session.scalar(
        select(Conversation)
        .where(
            Conversation.project_id == project_id,
            Conversation.conversation_type == ConversationType.PROJECT_GENERAL.value,
        )
        .order_by(Conversation.created_at.asc())
    )
    if existing is not None:
        return existing
    conv = Conversation(
        project_id=project_id,
        conversation_type=ConversationType.PROJECT_GENERAL.value,
        title="Project Execution Channel",
        created_by_user_id=actor_user_id,
    )
    session.add(conv)
    await session.flush()
    return conv


async def _serialize_messages(
    session: AsyncSession, messages: list[Message]
) -> list[MessageDto]:
    if not messages:
        return []
    sender_ids = list({m.sender_user_id for m in messages})
    profiles = (
        await session.scalars(select(UserProfile).where(UserProfile.user_id.in_(sender_ids)))
    ).all()
    name_map = {p.user_id: f"{p.first_name} {p.last_name}".strip() for p in profiles}

    doc_ids = [m.attachment_document_id for m in messages if m.attachment_document_id is not None]
    doc_map: dict[uuid.UUID, str] = {}
    if doc_ids:
        docs = (
            await session.scalars(
                select(Document)
                .where(Document.id.in_(doc_ids))
                .options(selectinload(Document.versions))
            )
        ).all()
        for d in docs:
            latest = d.versions[-1] if d.versions else None
            doc_map[d.id] = latest.original_filename if latest else d.title

    return [
        MessageDto(
            message_id=str(m.id),
            conversation_id=str(m.conversation_id),
            project_id=str(m.project_id),
            sender_user_id=str(m.sender_user_id),
            sender_name=name_map.get(m.sender_user_id, "DPH Participant"),
            body=m.body,
            attachment_document_id=(
                str(m.attachment_document_id) if m.attachment_document_id else None
            ),
            attachment_file_name=(
                doc_map.get(m.attachment_document_id) if m.attachment_document_id else None
            ),
            is_system_event=m.is_system_event,
            created_at=m.created_at.isoformat(),
        )
        for m in messages
    ]


@router.get(
    "/projects/{project_id}/conversations",
    response_model=list[ConversationDto],
    summary="List project-scoped conversation threads",
)
async def list_project_conversations(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ConversationDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(Conversation)
            .where(Conversation.project_id == project_id)
            .order_by(Conversation.updated_at.desc())
        )
    ).all()
    return [
        ConversationDto(
            conversation_id=str(c.id),
            project_id=str(c.project_id),
            conversation_type=c.conversation_type,
            title=c.title,
            created_by_user_id=str(c.created_by_user_id),
            is_archived=c.is_archived,
            last_message_at=c.last_message_at.isoformat() if c.last_message_at else None,
            created_at=c.created_at.isoformat(),
        )
        for c in items
    ]


@router.post(
    "/projects/{project_id}/conversations",
    response_model=ConversationDto,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project-scoped conversation thread",
)
async def create_project_conversation(
    project_id: uuid.UUID,
    payload: CreateConversationRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ConversationDto:
    await verify_project_write_access(session, project_id=project_id, principal=principal)
    conv = Conversation(
        project_id=project_id,
        conversation_type=payload.conversation_type.value,
        title=payload.title.strip(),
        created_by_user_id=principal.user.id,
    )
    session.add(conv)
    await session.flush()

    await record_audit_event(
        session,
        action="messaging.conversation_created",
        resource_type="conversation",
        resource_id=str(conv.id),
        actor_user_id=principal.user.id,
        new_values={"project_id": str(project_id), "title": conv.title},
        request=request,
    )
    await session.commit()
    return ConversationDto(
        conversation_id=str(conv.id),
        project_id=str(conv.project_id),
        conversation_type=conv.conversation_type,
        title=conv.title,
        created_by_user_id=str(conv.created_by_user_id),
        is_archived=conv.is_archived,
        last_message_at=None,
        created_at=conv.created_at.isoformat(),
    )


@router.get(
    "/projects/{project_id}/messages",
    response_model=list[MessageDto],
    summary="List chronological project messages (supports optional conversation_id filter)",
)
async def list_project_messages(
    project_id: uuid.UUID,
    conversation_id: uuid.UUID | None = Query(default=None),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[MessageDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    stmt = select(Message).where(Message.project_id == project_id)
    if conversation_id is not None:
        stmt = stmt.where(Message.conversation_id == conversation_id)
    messages = (await session.scalars(stmt.order_by(Message.created_at.asc()))).all()
    return await _serialize_messages(session, list(messages))


@router.post(
    "/projects/{project_id}/messages",
    response_model=MessageDto,
    status_code=status.HTTP_201_CREATED,
    summary="Post a message (with optional Private Vault file attachment) to a project conversation",
)
async def post_project_message(
    project_id: uuid.UUID,
    payload: PostMessageRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MessageDto:
    project = await verify_project_write_access(
        session, project_id=project_id, principal=principal
    )

    if payload.conversation_id:
        try:
            conv_uuid = uuid.UUID(payload.conversation_id)
        except ValueError as exc:
            raise DPHAppException(
                code="INVALID_CONVERSATION_ID",
                message="conversation_id must be a valid UUID.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc
        conv = await session.scalar(
            select(Conversation).where(
                Conversation.id == conv_uuid, Conversation.project_id == project.id
            )
        )
        if conv is None:
            raise DPHAppException(
                code="CONVERSATION_NOT_FOUND",
                message="Conversation thread not found for this project.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
    else:
        conv = await _ensure_default_conversation(
            session, project_id=project.id, actor_user_id=principal.user.id
        )

    attachment_uuid: uuid.UUID | None = None
    if payload.attachment_document_id:
        try:
            attachment_uuid = uuid.UUID(payload.attachment_document_id)
        except ValueError as exc:
            raise DPHAppException(
                code="INVALID_ATTACHMENT_ID",
                message="attachment_document_id must be a valid UUID.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

        doc = await session.scalar(
            select(Document)
            .where(Document.id == attachment_uuid, Document.project_id == project.id)
            .options(selectinload(Document.versions))
        )
        if doc is None:
            raise DPHAppException(
                code="ATTACHMENT_NOT_IN_PROJECT",
                message="Attached Vault document was not found in this project.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        latest_ver = doc.versions[-1] if doc.versions else None
        if latest_ver is None or latest_ver.malware_scan_status != MalwareScanStatus.CLEAN.value:
            raise DPHAppException(
                code="ATTACHMENT_QUARANTINED",
                message="Unscanned or quarantined documents cannot be attached to project messages.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    now = datetime.now(timezone.utc)
    msg = Message(
        conversation_id=conv.id,
        project_id=project.id,
        sender_user_id=principal.user.id,
        body=payload.body.strip(),
        attachment_document_id=attachment_uuid,
        is_system_event=False,
        created_at=now,
    )
    conv.last_message_at = now
    session.add(msg)
    await session.flush()

    # Notify Investor & active assigned execution members (excluding sender)
    recipient_ids: set[uuid.UUID] = {project.investor_user_id}
    for member in project.members:
        if member.assignment_status in {
            AssignmentStatus.INVITED.value,
            AssignmentStatus.ACCEPTED.value,
        }:
            recipient_ids.add(member.user_id)
    recipient_ids.discard(principal.user.id)

    for uid in recipient_ids:
        await emit_user_notification(
            session,
            user_id=uid,
            project_id=project.id,
            category=NotificationCategory.MESSAGE.value,
            title=f"New message in {project.project_code}",
            body=msg.body[:180],
            action_url=f"/communications?projectId={project.id}",
        )

    await record_audit_event(
        session,
        action="messaging.message_posted",
        resource_type="message",
        resource_id=str(msg.id),
        actor_user_id=principal.user.id,
        new_values={
            "project_id": str(project.id),
            "conversation_id": str(conv.id),
            "has_attachment": attachment_uuid is not None,
            "is_admin_actor": bool(principal.roles & ADMIN_SLUGS),
        },
        request=request,
    )
    await session.commit()

    serialized = await _serialize_messages(session, [msg])
    return serialized[0]
