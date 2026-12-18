"""User Profile, Investor Identity Verification (KYC), and Family Observer Delegation endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_any_role,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.integrations.kyc_and_notifications import get_kyc_adapter
from app.models.foundation import Role
from app.models.identity import (
    User,
    UserProfile,
    UserRole,
    VerificationRecord,
    VerificationRequest,
    VerificationStatus,
    VerificationSubjectType,
)
from app.modules.users.schemas import (
    GrantFamilyObserverRequest,
    ScopedRoleItem,
    SubmitKycRequest,
    UpdateUserProfileRequest,
    UserMeResponse,
    VerificationRequestSummaryDto,
    VerificationTimelineRecordDto,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/users", tags=["Users, Profiles & KYC"])


def _serialize_me(principal: AuthenticatedPrincipal, profile: UserProfile) -> UserMeResponse:
    u = principal.user
    return UserMeResponse(
        user_id=str(u.id),
        email=u.email,
        phone_number=u.phone_number,
        first_name=profile.first_name,
        last_name=profile.last_name,
        country_of_residence_iso=profile.country_of_residence_iso,
        nationality_iso=profile.nationality_iso,
        preferred_language=profile.preferred_language,
        timezone=profile.timezone,
        is_email_verified=u.is_email_verified,
        is_phone_verified=u.is_phone_verified,
        mfa_enabled=u.mfa_enabled,
        account_status=u.account_status,
        kyc_verification_status=u.kyc_verification_status,
        roles=sorted(principal.roles),
        project_scoped_roles=[
            ScopedRoleItem(role=slug, scope_project_id=str(pid))
            for slug, pid in principal.project_scoped_roles
        ],
        is_read_only_observer=principal.is_strictly_read_only,
    )


@router.get("/me", response_model=UserMeResponse, summary="Get authenticated user profile & roles")
async def get_me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UserMeResponse:
    profile = await session.scalar(
        select(UserProfile).where(UserProfile.user_id == principal.user.id)
    )
    if profile is None:
        raise DPHAppException(
            code="PROFILE_NOT_FOUND",
            message="User profile record is missing.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _serialize_me(principal, profile)


@router.patch("/me", response_model=UserMeResponse, summary="Update personal profile details")
async def update_me(
    payload: UpdateUserProfileRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UserMeResponse:
    profile = await session.scalar(
        select(UserProfile).where(UserProfile.user_id == principal.user.id)
    )
    if profile is None:
        raise DPHAppException(
            code="PROFILE_NOT_FOUND",
            message="User profile record is missing.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    updates = payload.model_dump(exclude_none=True)
    for field_name, value in updates.items():
        if field_name in {"country_of_residence_iso", "nationality_iso"}:
            value = str(value).upper()
        setattr(profile, field_name, value)

    await record_audit_event(
        session,
        action="users.profile_updated",
        resource_type="user_profile",
        resource_id=str(profile.id),
        actor_user_id=principal.user.id,
        new_values=updates,
        request=request,
    )
    await session.commit()
    return _serialize_me(principal, profile)


@router.post(
    "/me/kyc",
    response_model=VerificationRequestSummaryDto,
    status_code=status.HTTP_201_CREATED,
    summary="Submit identity document & liveness check for KYC verification",
)
async def submit_identity_kyc(
    payload: SubmitKycRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> VerificationRequestSummaryDto:
    profile = await session.scalar(
        select(UserProfile).where(UserProfile.user_id == principal.user.id)
    )
    if profile is None:
        raise DPHAppException(
            code="PROFILE_NOT_FOUND",
            message="User profile record is missing.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    adapter = get_kyc_adapter()
    assessment = await adapter.submit_identity_check(
        user_id=principal.user.id,
        document_type=payload.identity_document_type,
        document_reference=payload.identity_document_reference,
        liveness_reference=payload.liveness_selfie_reference,
    )

    previous_status = principal.user.kyc_verification_status
    profile.identity_document_type = payload.identity_document_type
    profile.identity_document_reference = payload.identity_document_reference
    profile.liveness_check_reference = payload.liveness_selfie_reference

    # Never automatically mark as `verified`; transition to `under_review` / `submitted`
    principal.user.kyc_verification_status = assessment.recommended_status

    ver_req = VerificationRequest(
        user_id=principal.user.id,
        subject_type=VerificationSubjectType.INVESTOR_KYC.value,
        subject_id=str(principal.user.id),
        status=assessment.recommended_status,
        provider_adapter=assessment.provider_name,
        is_sandbox=assessment.is_sandbox,
        submitted_evidence={
            "identity_document_type": payload.identity_document_type,
            "identity_document_reference": payload.identity_document_reference,
            "liveness_selfie_reference": payload.liveness_selfie_reference,
            "provider_reference": assessment.provider_reference,
        },
    )
    session.add(ver_req)
    await session.flush()

    rec = VerificationRecord(
        verification_request_id=ver_req.id,
        actor_user_id=principal.user.id,
        from_status=previous_status,
        to_status=assessment.recommended_status,
        provider_name=assessment.provider_name,
        is_sandbox=assessment.is_sandbox,
        notes=assessment.summary_note,
    )
    session.add(rec)

    await record_audit_event(
        session,
        action="verification.kyc_submitted",
        resource_type="verification_request",
        resource_id=str(ver_req.id),
        actor_user_id=principal.user.id,
        new_values={
            "status": ver_req.status,
            "provider_adapter": ver_req.provider_adapter,
            "is_sandbox": ver_req.is_sandbox,
        },
        request=request,
    )
    await session.commit()

    return VerificationRequestSummaryDto(
        request_id=str(ver_req.id),
        subject_type=ver_req.subject_type,
        status=ver_req.status,
        provider_adapter=ver_req.provider_adapter,
        is_sandbox=ver_req.is_sandbox,
        review_notes=ver_req.review_notes,
        created_at=ver_req.created_at.isoformat(),
        records=[
            VerificationTimelineRecordDto(
                from_status=rec.from_status,
                to_status=rec.to_status,
                provider_name=rec.provider_name,
                is_sandbox=rec.is_sandbox,
                notes=rec.notes,
                created_at=rec.created_at.isoformat(),
            )
        ],
    )


@router.get(
    "/me/verification-history",
    response_model=list[VerificationRequestSummaryDto],
    summary="List chronological verification requests and status history",
)
async def list_my_verification_history(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[VerificationRequestSummaryDto]:
    items = (
        await session.scalars(
            select(VerificationRequest)
            .where(VerificationRequest.user_id == principal.user.id)
            .options(selectinload(VerificationRequest.records))
            .order_by(VerificationRequest.created_at.desc())
        )
    ).all()

    return [
        VerificationRequestSummaryDto(
            request_id=str(req.id),
            subject_type=req.subject_type,
            status=req.status,
            provider_adapter=req.provider_adapter,
            is_sandbox=req.is_sandbox,
            review_notes=req.review_notes,
            created_at=req.created_at.isoformat(),
            records=[
                VerificationTimelineRecordDto(
                    from_status=r.from_status,
                    to_status=r.to_status,
                    provider_name=r.provider_name,
                    is_sandbox=r.is_sandbox,
                    notes=r.notes,
                    created_at=r.created_at.isoformat(),
                )
                for r in req.records
            ],
        )
        for req in items
    ]


@router.post(
    "/observers/grant",
    status_code=status.HTTP_201_CREATED,
    summary="Investor grants project-scoped read-only Family Observer access",
)
async def grant_family_observer_access(
    payload: GrantFamilyObserverRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.INVESTOR)),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, object]:
    try:
        project_uuid = uuid.UUID(payload.scope_project_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_PROJECT_ID",
            message="scope_project_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    target_user = await session.scalar(
        select(User).where(
            User.email == payload.observer_email.strip().lower(),
            User.deleted_at.is_(None),
        )
    )
    if target_user is None:
        raise DPHAppException(
            code="OBSERVER_ACCOUNT_NOT_FOUND",
            message="Family member must register a DPH account before observer access is linked.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    observer_role = await session.scalar(
        select(Role).where(Role.slug == SystemRole.FAMILY_OBSERVER.value)
    )
    if observer_role is None:
        raise DPHAppException(
            code="ROLES_NOT_SEEDED",
            message="Family Observer role is missing.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    existing = await session.scalar(
        select(UserRole).where(
            UserRole.user_id == target_user.id,
            UserRole.role_id == observer_role.id,
            UserRole.scope_project_id == project_uuid,
        )
    )
    if existing is None:
        session.add(
            UserRole(
                user_id=target_user.id,
                role_id=observer_role.id,
                scope_project_id=project_uuid,
                granted_by_user_id=principal.user.id,
            )
        )
        await record_audit_event(
            session,
            action="users.family_observer_granted",
            resource_type="project",
            resource_id=str(project_uuid),
            actor_user_id=principal.user.id,
            new_values={"observer_user_id": str(target_user.id), "is_read_only": True},
            request=request,
        )
        await session.commit()

    return {
        "observer_user_id": str(target_user.id),
        "scope_project_id": str(project_uuid),
        "role": SystemRole.FAMILY_OBSERVER.value,
        "is_read_only": True,
        "can_approve_payments": False,
        "can_modify_contracts": False,
    }


@router.delete(
    "/observers/{observer_user_id}/{scope_project_id}",
    summary="Investor revokes Family Observer access from a project",
)
async def revoke_family_observer_access(
    observer_user_id: uuid.UUID,
    scope_project_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.INVESTOR)),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    observer_role = await session.scalar(
        select(Role).where(Role.slug == SystemRole.FAMILY_OBSERVER.value)
    )
    if observer_role:
        await session.execute(
            delete(UserRole).where(
                UserRole.user_id == observer_user_id,
                UserRole.role_id == observer_role.id,
                UserRole.scope_project_id == scope_project_id,
            )
        )
        await record_audit_event(
            session,
            action="users.family_observer_revoked",
            resource_type="project",
            resource_id=str(scope_project_id),
            actor_user_id=principal.user.id,
            new_values={"observer_user_id": str(observer_user_id)},
            request=request,
        )
        await session.commit()
    return {"status": "revoked"}
