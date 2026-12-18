"""Verification Officer & Compliance review queue and decision endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, require_verification_reviewer
from app.core.exceptions import DPHAppException
from app.models.identity import (
    ProfessionalProfile,
    User,
    UserProfile,
    VerificationRecord,
    VerificationRequest,
    VerificationStatus,
    VerificationSubjectType,
)
from app.modules.verification.schemas import (
    AdminVerificationDecisionRequest,
    AdminVerificationQueueItemDto,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/admin/verifications", tags=["Admin — Verification Workflows"])


@router.get(
    "",
    response_model=list[AdminVerificationQueueItemDto],
    summary="List KYC and professional verification requests for Officer review",
)
async def list_verification_requests(
    status_filter: str | None = Query(default=None, alias="status"),
    subject_type: str | None = Query(default=None),
    _principal: AuthenticatedPrincipal = Depends(require_verification_reviewer),
    session: AsyncSession = Depends(get_db_session),
) -> list[AdminVerificationQueueItemDto]:
    stmt = (
        select(VerificationRequest, User, UserProfile)
        .join(User, User.id == VerificationRequest.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .order_by(VerificationRequest.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(VerificationRequest.status == status_filter)
    if subject_type:
        stmt = stmt.where(VerificationRequest.subject_type == subject_type)

    rows = (await session.execute(stmt)).all()
    items: list[AdminVerificationQueueItemDto] = []
    for req, usr, uprof in rows:
        full_name = f"{uprof.first_name} {uprof.last_name}" if uprof else usr.email
        items.append(
            AdminVerificationQueueItemDto(
                request_id=str(req.id),
                user_id=str(req.user_id),
                applicant_email=usr.email,
                applicant_name=full_name,
                subject_type=req.subject_type,
                subject_id=req.subject_id,
                status=req.status,
                provider_adapter=req.provider_adapter,
                is_sandbox=req.is_sandbox,
                submitted_evidence=req.submitted_evidence,
                review_notes=req.review_notes,
                reviewed_by_user_id=str(req.reviewed_by_user_id) if req.reviewed_by_user_id else None,
                reviewed_at=req.reviewed_at.isoformat() if req.reviewed_at else None,
                created_at=req.created_at.isoformat(),
            )
        )
    return items


@router.post(
    "/{request_id}/decision",
    response_model=AdminVerificationQueueItemDto,
    summary="Record Verification Officer decision (Under Review, Verified, Rejected, Suspended, Expired)",
)
async def decide_verification_request(
    request_id: uuid.UUID,
    payload: AdminVerificationDecisionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_verification_reviewer),
    session: AsyncSession = Depends(get_db_session),
) -> AdminVerificationQueueItemDto:
    ver_req = await session.scalar(
        select(VerificationRequest).where(VerificationRequest.id == request_id)
    )
    if ver_req is None:
        raise DPHAppException(
            code="VERIFICATION_REQUEST_NOT_FOUND",
            message="Verification request not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    # Separation of duties: an officer cannot verify their own personal or professional dossier
    if ver_req.user_id == principal.user.id:
        raise DPHAppException(
            code="SELF_VERIFICATION_PROHIBITED",
            message="Verification Officers are prohibited from reviewing their own verification requests.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(timezone.utc)
    previous_status = ver_req.status
    new_status = payload.decision_status

    ver_req.status = new_status
    ver_req.reviewed_by_user_id = principal.user.id
    ver_req.reviewed_at = now
    ver_req.review_notes = payload.review_notes.strip()

    target_user = await session.scalar(select(User).where(User.id == ver_req.user_id))
    target_uprof = await session.scalar(
        select(UserProfile).where(UserProfile.user_id == ver_req.user_id)
    )

    if ver_req.subject_type == VerificationSubjectType.INVESTOR_KYC.value and target_user:
        target_user.kyc_verification_status = new_status
    elif ver_req.subject_type == VerificationSubjectType.PROFESSIONAL_ONBOARDING.value:
        prof = await session.scalar(
            select(ProfessionalProfile)
            .where(ProfessionalProfile.user_id == ver_req.user_id)
            .options(selectinload(ProfessionalProfile.licences))
        )
        if prof:
            prof.verification_status = new_status
            if new_status == VerificationStatus.VERIFIED.value:
                prof.verified_at = now
                prof.verified_by_user_id = principal.user.id
            else:
                prof.verified_at = None
                prof.verified_by_user_id = None
            for lic in prof.licences:
                lic.verification_status = new_status

    session.add(
        VerificationRecord(
            verification_request_id=ver_req.id,
            actor_user_id=principal.user.id,
            from_status=previous_status,
            to_status=new_status,
            provider_name="dph_verification_officer",
            is_sandbox=False,
            notes=ver_req.review_notes,
        )
    )

    await record_audit_event(
        session,
        action="verification.decision_recorded",
        resource_type="verification_request",
        resource_id=str(ver_req.id),
        actor_user_id=principal.user.id,
        old_values={"status": previous_status},
        new_values={"status": new_status, "review_notes": ver_req.review_notes},
        request=request,
    )
    await session.commit()

    applicant_email = target_user.email if target_user else "unknown"
    applicant_name = (
        f"{target_uprof.first_name} {target_uprof.last_name}"
        if target_uprof
        else applicant_email
    )

    return AdminVerificationQueueItemDto(
        request_id=str(ver_req.id),
        user_id=str(ver_req.user_id),
        applicant_email=applicant_email,
        applicant_name=applicant_name,
        subject_type=ver_req.subject_type,
        subject_id=ver_req.subject_id,
        status=ver_req.status,
        provider_adapter=ver_req.provider_adapter,
        is_sandbox=ver_req.is_sandbox,
        submitted_evidence=ver_req.submitted_evidence,
        review_notes=ver_req.review_notes,
        reviewed_by_user_id=str(principal.user.id),
        reviewed_at=now.isoformat(),
        created_at=ver_req.created_at.isoformat(),
    )
