"""Professional Onboarding, Qualifications, Licences, and Verified Marketplace Directory API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, require_any_role
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.models.identity import (
    ProfessionalCategory,
    ProfessionalLicence,
    ProfessionalProfile,
    ProfessionalQualification,
    UserProfile,
    VerificationRecord,
    VerificationRequest,
    VerificationStatus,
    VerificationSubjectType,
)
from app.modules.professionals.schemas import (
    ProfessionalCategoryDto,
    ProfessionalLicenceDto,
    ProfessionalOnboardingRequest,
    ProfessionalProfileResponse,
    ProfessionalQualificationDto,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/professionals", tags=["Professionals & Onboarding"])


def _serialize_prof(
    prof: ProfessionalProfile,
    full_name: str,
    verification_request_id: str | None = None,
) -> ProfessionalProfileResponse:
    return ProfessionalProfileResponse(
        profile_id=str(prof.id),
        user_id=str(prof.user_id),
        full_name=full_name,
        business_name=prof.business_name,
        business_registration_number=prof.business_registration_number,
        headline=prof.headline,
        bio=prof.bio,
        years_of_experience=prof.years_of_experience,
        service_country_iso=prof.service_country_iso,
        service_states=prof.service_states,
        service_categories=prof.service_categories,
        verification_status=prof.verification_status,
        # CRITICAL RULE (Section 6): Verified badge activates ONLY when status == "verified"
        is_verified_badge_active=(prof.verification_status == VerificationStatus.VERIFIED.value),
        verified_at=prof.verified_at.isoformat() if prof.verified_at else None,
        qualifications=[
            ProfessionalQualificationDto(
                id=str(q.id),
                institution=q.institution,
                qualification_title=q.qualification_title,
                graduation_year=q.graduation_year,
            )
            for q in prof.qualifications
        ],
        licences=[
            ProfessionalLicenceDto(
                id=str(lic.id),
                regulatory_body=lic.regulatory_body,
                association_name=lic.association_name,
                licence_number=lic.licence_number,
                expiry_date=lic.expiry_date.isoformat() if lic.expiry_date else None,
                verification_status=lic.verification_status,
            )
            for lic in prof.licences
        ],
        verification_request_id=verification_request_id,
    )


@router.get(
    "/categories",
    response_model=list[ProfessionalCategoryDto],
    summary="List approved professional service categories",
)
async def list_professional_categories(
    session: AsyncSession = Depends(get_db_session),
) -> list[ProfessionalCategoryDto]:
    cats = (
        await session.scalars(
            select(ProfessionalCategory)
            .where(ProfessionalCategory.is_active.is_(True))
            .order_by(ProfessionalCategory.name)
        )
    ).all()
    return [
        ProfessionalCategoryDto(
            slug=c.slug,
            name=c.name,
            requires_regulatory_licence=c.requires_regulatory_licence,
        )
        for c in cats
    ]


@router.post(
    "/onboarding",
    response_model=ProfessionalProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit professional credentials, licences, and portfolio for Verification Officer review",
)
async def submit_professional_onboarding(
    payload: ProfessionalOnboardingRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.PROFESSIONAL)),
    session: AsyncSession = Depends(get_db_session),
) -> ProfessionalProfileResponse:
    user_profile = await session.scalar(
        select(UserProfile).where(UserProfile.user_id == principal.user.id)
    )
    full_name = (
        f"{user_profile.first_name} {user_profile.last_name}"
        if user_profile
        else principal.user.email
    )

    prof = await session.scalar(
        select(ProfessionalProfile)
        .where(ProfessionalProfile.user_id == principal.user.id)
        .options(
            selectinload(ProfessionalProfile.qualifications),
            selectinload(ProfessionalProfile.licences),
        )
    )

    previous_status: str | None = prof.verification_status if prof else None

    if prof is None:
        prof = ProfessionalProfile(
            user_id=principal.user.id,
            business_name=payload.business_name,
            business_registration_number=payload.business_registration_number,
            headline=payload.headline.strip(),
            bio=payload.bio.strip(),
            years_of_experience=payload.years_of_experience,
            service_country_iso=payload.service_country_iso.upper(),
            service_states=[s.upper() for s in payload.service_states],
            service_categories=payload.service_categories,
            portfolio_entries=[p.model_dump(mode="json") for p in payload.portfolio_entries],
            professional_references=[
                r.model_dump(mode="json") for r in payload.professional_references
            ],
            verification_status=VerificationStatus.SUBMITTED.value,
        )
        session.add(prof)
        await session.flush()
    else:
        prof.business_name = payload.business_name
        prof.business_registration_number = payload.business_registration_number
        prof.headline = payload.headline.strip()
        prof.bio = payload.bio.strip()
        prof.years_of_experience = payload.years_of_experience
        prof.service_country_iso = payload.service_country_iso.upper()
        prof.service_states = [s.upper() for s in payload.service_states]
        prof.service_categories = payload.service_categories
        prof.portfolio_entries = [p.model_dump(mode="json") for p in payload.portfolio_entries]
        prof.professional_references = [
            r.model_dump(mode="json") for r in payload.professional_references
        ]
        # Re-submission resets verification status to `submitted` pending re-review
        prof.verification_status = VerificationStatus.SUBMITTED.value
        prof.verified_at = None
        prof.verified_by_user_id = None
        prof.qualifications.clear()
        prof.licences.clear()
        await session.flush()

    for q in payload.qualifications:
        session.add(
            ProfessionalQualification(
                professional_profile_id=prof.id,
                institution=q.institution.strip(),
                qualification_title=q.qualification_title.strip(),
                graduation_year=q.graduation_year,
                document_reference=q.document_reference,
            )
        )

    for lic in payload.licences:
        session.add(
            ProfessionalLicence(
                professional_profile_id=prof.id,
                regulatory_body=lic.regulatory_body.strip().upper(),
                association_name=lic.association_name,
                licence_number=lic.licence_number.strip(),
                issued_date=lic.issued_date,
                expiry_date=lic.expiry_date,
                document_reference=lic.document_reference,
                verification_status=VerificationStatus.SUBMITTED.value,
            )
        )

    ver_req = VerificationRequest(
        user_id=principal.user.id,
        subject_type=VerificationSubjectType.PROFESSIONAL_ONBOARDING.value,
        subject_id=str(prof.id),
        status=VerificationStatus.SUBMITTED.value,
        provider_adapter="manual_officer_review",
        is_sandbox=False,
        submitted_evidence={
            "business_name": prof.business_name,
            "business_registration_number": prof.business_registration_number,
            "service_categories": prof.service_categories,
            "licences_count": len(payload.licences),
            "qualifications_count": len(payload.qualifications),
        },
    )
    session.add(ver_req)
    await session.flush()

    session.add(
        VerificationRecord(
            verification_request_id=ver_req.id,
            actor_user_id=principal.user.id,
            from_status=previous_status,
            to_status=VerificationStatus.SUBMITTED.value,
            provider_name="manual_officer_review",
            is_sandbox=False,
            notes="Professional onboarding dossier submitted; awaiting Verification Officer review.",
        )
    )

    await record_audit_event(
        session,
        action="professionals.onboarding_submitted",
        resource_type="professional_profile",
        resource_id=str(prof.id),
        actor_user_id=principal.user.id,
        new_values={
            "verification_status": prof.verification_status,
            "verification_request_id": str(ver_req.id),
        },
        request=request,
    )
    await session.commit()
    reloaded_prof = await session.scalar(
        select(ProfessionalProfile)
        .where(ProfessionalProfile.id == prof.id)
        .options(
            selectinload(ProfessionalProfile.qualifications),
            selectinload(ProfessionalProfile.licences),
        )
    )
    assert reloaded_prof is not None
    return _serialize_prof(reloaded_prof, full_name, verification_request_id=str(ver_req.id))


@router.get(
    "/me",
    response_model=ProfessionalProfileResponse,
    summary="Get authenticated professional's profile and verification status",
)
async def get_my_professional_profile(
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.PROFESSIONAL)),
    session: AsyncSession = Depends(get_db_session),
) -> ProfessionalProfileResponse:
    prof = await session.scalar(
        select(ProfessionalProfile)
        .where(ProfessionalProfile.user_id == principal.user.id)
        .options(
            selectinload(ProfessionalProfile.qualifications),
            selectinload(ProfessionalProfile.licences),
        )
    )
    if prof is None:
        raise DPHAppException(
            code="PROFESSIONAL_PROFILE_NOT_FOUND",
            message="No professional profile submitted yet.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    user_profile = await session.scalar(
        select(UserProfile).where(UserProfile.user_id == principal.user.id)
    )
    full_name = (
        f"{user_profile.first_name} {user_profile.last_name}"
        if user_profile
        else principal.user.email
    )
    return _serialize_prof(prof, full_name)


@router.get(
    "/directory",
    response_model=list[ProfessionalProfileResponse],
    summary="Browse ONLY verified professionals in the DPH marketplace",
)
async def browse_verified_professionals(
    country_iso: str = Query(default="NG", min_length=2, max_length=2),
    category: str | None = Query(default=None),
    state_code: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProfessionalProfileResponse]:
    rows = (
        await session.execute(
            select(ProfessionalProfile, UserProfile)
            .join(UserProfile, UserProfile.user_id == ProfessionalProfile.user_id)
            .where(
                ProfessionalProfile.verification_status == VerificationStatus.VERIFIED.value,
                ProfessionalProfile.service_country_iso == country_iso.upper(),
            )
            .options(
                selectinload(ProfessionalProfile.qualifications),
                selectinload(ProfessionalProfile.licences),
            )
        )
    ).all()

    results: list[ProfessionalProfileResponse] = []
    for prof, uprof in rows:
        if category and category not in prof.service_categories:
            continue
        if state_code and state_code.upper() not in prof.service_states:
            continue
        results.append(_serialize_prof(prof, f"{uprof.first_name} {uprof.last_name}"))
    return results


@router.get(
    "/directory/{profile_id}",
    response_model=ProfessionalProfileResponse,
    summary="Inspect an individual Verified Professional's full profile, portfolio, and licences",
)
async def get_verified_professional_detail(
    profile_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ProfessionalProfileResponse:
    import uuid as _uuid

    try:
        prof_uuid = _uuid.UUID(profile_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_PROFILE_ID",
            message="profile_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    row = (
        await session.execute(
            select(ProfessionalProfile, UserProfile)
            .join(UserProfile, UserProfile.user_id == ProfessionalProfile.user_id)
            .where(
                ProfessionalProfile.id == prof_uuid,
                ProfessionalProfile.verification_status == VerificationStatus.VERIFIED.value,
            )
            .options(
                selectinload(ProfessionalProfile.qualifications),
                selectinload(ProfessionalProfile.licences),
            )
        )
    ).first()

    if row is None:
        raise DPHAppException(
            code="VERIFIED_PROFESSIONAL_NOT_FOUND",
            message="Verified professional profile not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    prof, uprof = row
    return _serialize_prof(prof, f"{uprof.first_name} {uprof.last_name}")
