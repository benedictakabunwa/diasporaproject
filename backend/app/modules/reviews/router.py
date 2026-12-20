"""Project Handover Completion & Verified Professional Reviews/Ratings API (§8, §18 #20)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, get_current_principal, require_write_capable_principal
from app.core.exceptions import DPHAppException
from app.models.communication import Dispute, DisputeStatus, NotificationCategory
from app.models.projects import AssignmentStatus, ProjectLifecycleStatus
from app.models.reviews import Review
from app.modules.projects.access import (
    ADMIN_SLUGS,
    append_project_transition,
    load_project_with_relations,
    verify_project_read_access,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import emit_user_notification

router = APIRouter(tags=["Project Completion & Reviews"])


class CompleteProjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handover_notes: str = Field(min_length=10, max_length=2000)


class CreateReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    professional_user_id: str
    rating: int = Field(ge=1, le=5)
    headline: str = Field(min_length=4, max_length=200)
    comment: str = Field(min_length=10, max_length=3000)


class ReviewDto(BaseModel):
    review_id: str
    project_id: str
    reviewer_user_id: str
    professional_user_id: str
    rating: int
    headline: str
    comment: str
    is_verified_completion: bool
    created_at: str


class ProfessionalRatingSummaryDto(BaseModel):
    professional_user_id: str
    total_reviews: int
    average_rating: float | None
    reviews: list[ReviewDto]


def _serialize_review(r: Review) -> ReviewDto:
    return ReviewDto(
        review_id=str(r.id),
        project_id=str(r.project_id),
        reviewer_user_id=str(r.reviewer_user_id),
        professional_user_id=str(r.professional_user_id),
        rating=r.rating,
        headline=r.headline,
        comment=r.comment,
        is_verified_completion=r.is_verified_completion,
        created_at=r.created_at.isoformat(),
    )


@router.post(
    "/projects/{project_id}/complete",
    summary="Complete project handover (Investor or Operations; blocked while open disputes hold payouts)",
)
async def complete_project_handover(
    project_id: uuid.UUID,
    payload: CompleteProjectRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    project = await load_project_with_relations(session, project_id)
    is_admin = bool(principal.roles & ADMIN_SLUGS)
    if not is_admin and project.investor_user_id != principal.user.id:
        raise DPHAppException(
            code="PROJECT_COMPLETION_FORBIDDEN",
            message="Only the project investor or Operations staff can sign off project handover.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    open_holds = await session.scalar(
        select(Dispute).where(
            Dispute.project_id == project.id,
            Dispute.hold_project_payouts.is_(True),
            Dispute.status.notin_([DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value]),
        )
    )
    if open_holds is not None or project.status == ProjectLifecycleStatus.DISPUTED.value:
        raise DPHAppException(
            code="PROJECT_UNDER_DISPUTE_HOLD",
            message="Project cannot be marked completed while an active dispute is open.",
            status_code=status.HTTP_409_CONFLICT,
        )

    if project.status != ProjectLifecycleStatus.COMPLETED.value:
        append_project_transition(
            session,
            project=project,
            to_status=ProjectLifecycleStatus.COMPLETED.value,
            actor_user_id=principal.user.id,
            notes=payload.handover_notes.strip(),
        )
        await record_audit_event(
            session,
            action="projects.completed",
            resource_type="project",
            resource_id=str(project.id),
            actor_user_id=principal.user.id,
            new_values={"status": ProjectLifecycleStatus.COMPLETED.value},
            request=request,
        )
        await session.commit()

    return {"project_id": str(project.id), "status": project.status}


@router.post(
    "/projects/{project_id}/reviews",
    response_model=ReviewDto,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a verified post-completion review for an assigned project professional",
)
async def submit_project_review(
    project_id: uuid.UUID,
    payload: CreateReviewRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ReviewDto:
    project = await load_project_with_relations(session, project_id)
    if project.investor_user_id != principal.user.id:
        raise DPHAppException(
            code="REVIEW_INVESTOR_ONLY",
            message="Only the project investor can submit reviews for participating professionals.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if project.status != ProjectLifecycleStatus.COMPLETED.value:
        raise DPHAppException(
            code="PROJECT_NOT_COMPLETED",
            message="Reviews can only be submitted after the project reaches completed status.",
            status_code=status.HTTP_409_CONFLICT,
        )

    try:
        pro_uuid = uuid.UUID(payload.professional_user_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_PROFESSIONAL_USER_ID",
            message="professional_user_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    is_member = any(
        m.user_id == pro_uuid and m.assignment_status == AssignmentStatus.ACCEPTED.value
        for m in project.members
    )
    if not is_member:
        raise DPHAppException(
            code="PROFESSIONAL_NOT_ASSIGNED_TO_PROJECT",
            message="Only professionals assigned to this project can be reviewed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    existing = await session.scalar(
        select(Review).where(
            Review.project_id == project.id,
            Review.reviewer_user_id == principal.user.id,
            Review.professional_user_id == pro_uuid,
        )
    )
    if existing is not None:
        raise DPHAppException(
            code="REVIEW_ALREADY_SUBMITTED",
            message="You have already submitted a review for this professional on this project.",
            status_code=status.HTTP_409_CONFLICT,
        )

    review = Review(
        project_id=project.id,
        reviewer_user_id=principal.user.id,
        professional_user_id=pro_uuid,
        rating=payload.rating,
        headline=payload.headline.strip(),
        comment=payload.comment.strip(),
        is_verified_completion=True,
    )
    session.add(review)
    await session.flush()

    await emit_user_notification(
        session,
        user_id=pro_uuid,
        project_id=project.id,
        category=NotificationCategory.PROJECT.value,
        title=f"New {payload.rating}-star project review on {project.project_code}",
        body=review.headline,
        action_url="/communications",
    )
    await record_audit_event(
        session,
        action="reviews.created",
        resource_type="review",
        resource_id=str(review.id),
        actor_user_id=principal.user.id,
        new_values={
            "project_id": str(project.id),
            "professional_user_id": str(pro_uuid),
            "rating": review.rating,
        },
        request=request,
    )
    await session.commit()
    return _serialize_review(review)


@router.get(
    "/projects/{project_id}/reviews",
    response_model=list[ReviewDto],
    summary="List reviews recorded for a project",
)
async def list_project_reviews(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ReviewDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    items = (
        await session.scalars(
            select(Review)
            .where(Review.project_id == project_id)
            .order_by(Review.created_at.desc())
        )
    ).all()
    return [_serialize_review(r) for r in items]


@router.get(
    "/professionals/{professional_user_id}/reviews",
    response_model=ProfessionalRatingSummaryDto,
    summary="Get real aggregated rating and verified reviews for a professional",
)
async def get_professional_reviews(
    professional_user_id: uuid.UUID,
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProfessionalRatingSummaryDto:
    items = (
        await session.scalars(
            select(Review)
            .where(Review.professional_user_id == professional_user_id)
            .order_by(Review.created_at.desc())
        )
    ).all()
    avg_val = await session.scalar(
        select(func.avg(Review.rating)).where(
            Review.professional_user_id == professional_user_id
        )
    )
    return ProfessionalRatingSummaryDto(
        professional_user_id=str(professional_user_id),
        total_reviews=len(items),
        average_rating=round(float(avg_val), 2) if avg_val is not None else None,
        reviews=[_serialize_review(r) for r in items],
    )
