"""Project Requests, Operations Intake Review, Scoped Projects, Opportunities, and Assignments API."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import or_, select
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
from app.core.roles import ADMIN_PORTAL_ROLES, SystemRole
from app.models.foundation import Country, Role
from app.models.identity import User, UserRole
from app.models.projects import (
    AssignmentStatus,
    BudgetStatus,
    Project,
    ProjectBudget,
    ProjectCategory,
    ProjectLifecycleStatus,
    ProjectLocation,
    ProjectMember,
    ProjectRequest,
    ProjectRequestStatus,
    ProjectStatusTransition,
)
from app.modules.projects.access import (
    ADMIN_SLUGS,
    format_decimal_4,
    parse_positive_decimal_money,
    require_verified_professional,
    verify_project_owning_investor,
    verify_project_read_access,
)
from app.modules.projects.schemas import (
    AdminReviewProjectRequestPayload,
    CreateProjectRequestPayload,
    InviteProjectSpecialistPayload,
    ProjectLocationDto,
    ProjectMemberDto,
    ProjectRequestDto,
    ProjectSummaryDto,
    ProjectTransitionDto,
    ProjectWorkspaceDetailDto,
    RespondToAssignmentPayload,
)
from app.modules.users.schemas import GrantFamilyObserverRequest
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Projects, Requests & Assignments"])


def _generate_project_code(country_iso: str) -> str:
    year = datetime.now(timezone.utc).year
    suffix = secrets.token_hex(3).upper()
    return f"DPH-{country_iso.upper()}-{year}-{suffix}"


def _serialize_project_summary(project: Project, category: ProjectCategory) -> ProjectSummaryDto:
    loc = project.location
    budget = project.budget
    return ProjectSummaryDto(
        project_id=str(project.id),
        project_code=project.project_code,
        investor_user_id=str(project.investor_user_id),
        category_slug=category.slug,
        category_name=category.name,
        country_iso=project.country_iso,
        currency_code=project.currency_code,
        title=project.title,
        description=project.description,
        status=project.status,
        baseline_budget_amount=format_decimal_4(budget.baseline_ceiling_amount) if budget else None,
        committed_budget_amount=format_decimal_4(budget.total_committed_amount) if budget else None,
        location=(
            ProjectLocationDto(
                country_iso=loc.country_iso,
                state_code=loc.state_code,
                city_or_locality=loc.city_or_locality,
                address_or_plot_hint=loc.address_or_plot_hint,
            )
            if loc
            else None
        ),
        created_at=project.created_at.isoformat(),
    )


def _serialize_project_workspace(
    project: Project, category: ProjectCategory
) -> ProjectWorkspaceDetailDto:
    summary = _serialize_project_summary(project, category)
    return ProjectWorkspaceDetailDto(
        **summary.model_dump(),
        members=[
            ProjectMemberDto(
                member_id=str(m.id),
                user_id=str(m.user_id),
                assigned_role=m.assigned_role,
                assignment_status=m.assignment_status,
                scope_of_responsibility=m.scope_of_responsibility,
                is_read_only=m.is_read_only,
                can_approve_payments=m.can_approve_payments,
                accepted_at=m.accepted_at.isoformat() if m.accepted_at else None,
            )
            for m in project.members
        ],
        transitions=[
            ProjectTransitionDto(
                from_status=t.from_status,
                to_status=t.to_status,
                notes_or_evidence=t.notes_or_evidence,
                created_at=t.created_at.isoformat(),
            )
            for t in project.status_transitions
        ],
    )


@router.post(
    "/projects/requests",
    response_model=ProjectRequestDto,
    status_code=status.HTTP_201_CREATED,
    summary="Investor submits a new Diaspora Project Request",
)
async def create_project_request(
    payload: CreateProjectRequestPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.INVESTOR)),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectRequestDto:
    category = await session.scalar(
        select(ProjectCategory).where(ProjectCategory.slug == payload.category_slug)
    )
    if category is None or not category.is_active:
        raise DPHAppException(
            code="CATEGORY_NOT_AVAILABLE",
            message=f"Project category '{payload.category_slug}' is not active for submission.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    country_iso = payload.country_iso.upper()
    country = await session.scalar(
        select(Country)
        .where(Country.iso_code == country_iso, Country.is_active.is_(True))
        .options(selectinload(Country.configuration), selectinload(Country.states))
    )
    if country is None:
        raise DPHAppException(
            code="COUNTRY_NOT_ACTIVE",
            message=f"Operating country '{country_iso}' is not active.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    currency = payload.currency_code.upper()
    supported_currencies = (
        country.configuration.supported_currencies
        if country.configuration
        else [country.default_currency]
    )
    if currency not in supported_currencies:
        raise DPHAppException(
            code="UNSUPPORTED_COUNTRY_CURRENCY",
            message=f"Currency '{currency}' is not enabled for {country.name}.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"supported_currencies": supported_currencies},
        )

    valid_state_codes = {s.code for s in country.states if s.is_active}
    state_code = payload.state_code.upper()
    if valid_state_codes and state_code not in valid_state_codes:
        raise DPHAppException(
            code="INVALID_STATE_CODE",
            message=f"State code '{state_code}' is not valid for {country.name}.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    budget_dec = parse_positive_decimal_money(
        payload.estimated_budget_amount, "estimated_budget_amount"
    )

    specific_reqs = dict(payload.specific_requirements)
    if payload.address_or_plot_hint:
        specific_reqs["address_or_plot_hint"] = payload.address_or_plot_hint.strip()

    proj_req = ProjectRequest(
        investor_user_id=principal.user.id,
        category_id=category.id,
        country_iso=country_iso,
        state_code=state_code,
        city_or_locality=payload.city_or_locality.strip(),
        title=payload.title.strip(),
        scope_summary=payload.scope_summary.strip(),
        specific_requirements=specific_reqs,
        estimated_budget_amount=budget_dec,
        currency_code=currency,
        desired_timeline_months=payload.desired_timeline_months,
        status=ProjectRequestStatus.SUBMITTED.value,
    )
    session.add(proj_req)
    await session.flush()

    await record_audit_event(
        session,
        action="projects.request_submitted",
        resource_type="project_request",
        resource_id=str(proj_req.id),
        actor_user_id=principal.user.id,
        new_values={
            "category": category.slug,
            "country_iso": country_iso,
            "estimated_budget_amount": format_decimal_4(budget_dec),
            "currency_code": currency,
        },
        request=request,
    )
    await session.commit()

    return ProjectRequestDto(
        id=str(proj_req.id),
        investor_user_id=str(proj_req.investor_user_id),
        category_slug=category.slug,
        category_name=category.name,
        country_iso=proj_req.country_iso,
        state_code=proj_req.state_code,
        city_or_locality=proj_req.city_or_locality,
        title=proj_req.title,
        scope_summary=proj_req.scope_summary,
        specific_requirements=proj_req.specific_requirements,
        estimated_budget_amount=format_decimal_4(proj_req.estimated_budget_amount),
        currency_code=proj_req.currency_code,
        desired_timeline_months=proj_req.desired_timeline_months,
        status=proj_req.status,
        review_notes=proj_req.review_notes,
        created_at=proj_req.created_at.isoformat(),
    )


@router.get(
    "/projects/requests",
    response_model=list[ProjectRequestDto],
    summary="List project requests (Investor's own requests or Admin queue)",
)
async def list_project_requests(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProjectRequestDto]:
    stmt = (
        select(ProjectRequest, ProjectCategory, Project.id)
        .join(ProjectCategory, ProjectCategory.id == ProjectRequest.category_id)
        .outerjoin(Project, Project.project_request_id == ProjectRequest.id)
        .order_by(ProjectRequest.created_at.desc())
    )
    if not (principal.roles & ADMIN_SLUGS):
        stmt = stmt.where(ProjectRequest.investor_user_id == principal.user.id)

    rows = (await session.execute(stmt)).all()
    return [
        ProjectRequestDto(
            id=str(pr.id),
            investor_user_id=str(pr.investor_user_id),
            category_slug=cat.slug,
            category_name=cat.name,
            country_iso=pr.country_iso,
            state_code=pr.state_code,
            city_or_locality=pr.city_or_locality,
            title=pr.title,
            scope_summary=pr.scope_summary,
            specific_requirements=pr.specific_requirements,
            estimated_budget_amount=format_decimal_4(pr.estimated_budget_amount),
            currency_code=pr.currency_code,
            desired_timeline_months=pr.desired_timeline_months,
            status=pr.status,
            review_notes=pr.review_notes,
            converted_project_id=str(proj_id) if proj_id else None,
            created_at=pr.created_at.isoformat(),
        )
        for pr, cat, proj_id in rows
    ]


@router.post(
    "/admin/project-requests/{request_id}/review",
    response_model=ProjectRequestDto,
    summary="Operations reviews a Project Request and opens it as an active RFP Project",
)
async def review_and_convert_project_request(
    request_id: uuid.UUID,
    payload: AdminReviewProjectRequestPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.OPERATIONS_MANAGER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectRequestDto:
    row = (
        await session.execute(
            select(ProjectRequest, ProjectCategory)
            .join(ProjectCategory, ProjectCategory.id == ProjectRequest.category_id)
            .where(ProjectRequest.id == request_id)
        )
    ).first()
    if row is None:
        raise DPHAppException(
            code="PROJECT_REQUEST_NOT_FOUND",
            message="Project request not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    proj_req, category = row

    if proj_req.status == ProjectRequestStatus.CONVERTED_TO_PROJECT.value:
        raise DPHAppException(
            code="REQUEST_ALREADY_CONVERTED",
            message="This project request has already been converted into a project.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(timezone.utc)
    proj_req.reviewed_by_user_id = principal.user.id
    proj_req.reviewed_at = now
    proj_req.review_notes = payload.review_notes.strip()

    converted_project_id: str | None = None

    if payload.decision == "reject":
        proj_req.status = ProjectRequestStatus.REJECTED.value
    else:
        proj_req.status = ProjectRequestStatus.CONVERTED_TO_PROJECT.value
        project = Project(
            project_code=_generate_project_code(proj_req.country_iso),
            project_request_id=proj_req.id,
            investor_user_id=proj_req.investor_user_id,
            category_id=proj_req.category_id,
            country_iso=proj_req.country_iso,
            currency_code=proj_req.currency_code,
            title=proj_req.title,
            description=proj_req.scope_summary,
            status=ProjectLifecycleStatus.AWAITING_PROPOSALS.value,
        )
        session.add(project)
        await session.flush()
        converted_project_id = str(project.id)

        session.add(
            ProjectLocation(
                project_id=project.id,
                country_iso=proj_req.country_iso,
                state_code=proj_req.state_code,
                city_or_locality=proj_req.city_or_locality,
                address_or_plot_hint=proj_req.specific_requirements.get("address_or_plot_hint"),
            )
        )

        # Register owning Investor as authoritative ProjectMember
        session.add(
            ProjectMember(
                project_id=project.id,
                user_id=proj_req.investor_user_id,
                assigned_role=SystemRole.INVESTOR.value,
                assignment_status=AssignmentStatus.ACCEPTED.value,
                scope_of_responsibility="Project Owner & Financial Decision Authority",
                is_read_only=False,
                can_approve_payments=True,
                assigned_by_user_id=principal.user.id,
                accepted_at=now,
            )
        )

        # Initialize baseline ProjectBudget envelope in the project's exact currency
        session.add(
            ProjectBudget(
                project_id=project.id,
                currency_code=proj_req.currency_code,
                baseline_ceiling_amount=proj_req.estimated_budget_amount,
                total_allocated_amount=Decimal("0.0000"),
                total_committed_amount=Decimal("0.0000"),
                total_disbursed_amount=Decimal("0.0000"),
                status=BudgetStatus.DRAFT.value,
            )
        )

        session.add(
            ProjectStatusTransition(
                project_id=project.id,
                actor_user_id=principal.user.id,
                from_status=ProjectLifecycleStatus.SUBMITTED.value,
                to_status=ProjectLifecycleStatus.AWAITING_PROPOSALS.value,
                notes_or_evidence=f"Operations approved request: {proj_req.review_notes}",
            )
        )

    await record_audit_event(
        session,
        action="projects.request_reviewed",
        resource_type="project_request",
        resource_id=str(proj_req.id),
        actor_user_id=principal.user.id,
        new_values={
            "decision": payload.decision,
            "converted_project_id": converted_project_id,
        },
        request=request,
    )
    await session.commit()

    return ProjectRequestDto(
        id=str(proj_req.id),
        investor_user_id=str(proj_req.investor_user_id),
        category_slug=category.slug,
        category_name=category.name,
        country_iso=proj_req.country_iso,
        state_code=proj_req.state_code,
        city_or_locality=proj_req.city_or_locality,
        title=proj_req.title,
        scope_summary=proj_req.scope_summary,
        specific_requirements=proj_req.specific_requirements,
        estimated_budget_amount=format_decimal_4(proj_req.estimated_budget_amount),
        currency_code=proj_req.currency_code,
        desired_timeline_months=proj_req.desired_timeline_months,
        status=proj_req.status,
        review_notes=proj_req.review_notes,
        converted_project_id=converted_project_id,
        created_at=proj_req.created_at.isoformat(),
    )


@router.get(
    "/projects/opportunities",
    response_model=list[ProjectSummaryDto],
    summary="Browse open RFP Project Opportunities (Verified Professionals Only)",
)
async def list_rfp_project_opportunities(
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.PROFESSIONAL)),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProjectSummaryDto]:
    prof = await require_verified_professional(session, user_id=principal.user.id)

    rows = (
        await session.execute(
            select(Project, ProjectCategory)
            .join(ProjectCategory, ProjectCategory.id == Project.category_id)
            .where(
                Project.country_iso == prof.service_country_iso,
                Project.status.in_(
                    [
                        ProjectLifecycleStatus.AWAITING_PROPOSALS.value,
                        ProjectLifecycleStatus.PROPOSAL_RECEIVED.value,
                    ]
                ),
            )
            .options(selectinload(Project.location), selectinload(Project.budget))
            .order_by(Project.created_at.desc())
        )
    ).all()

    return [_serialize_project_summary(proj, cat) for proj, cat in rows]


@router.get(
    "/projects",
    response_model=list[ProjectSummaryDto],
    summary="List projects visible to the authenticated user (Investor, Observer, Assigned Pro, or Admin)",
)
async def list_my_scoped_projects(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProjectSummaryDto]:
    stmt = (
        select(Project, ProjectCategory)
        .join(ProjectCategory, ProjectCategory.id == Project.category_id)
        .options(selectinload(Project.location), selectinload(Project.budget))
        .order_by(Project.created_at.desc())
    )

    if not (principal.roles & ADMIN_SLUGS):
        scoped_observer_ids = [
            pid
            for role_slug, pid in principal.project_scoped_roles
            if role_slug == SystemRole.FAMILY_OBSERVER.value
        ]
        member_subquery = select(ProjectMember.project_id).where(
            ProjectMember.user_id == principal.user.id,
            ProjectMember.assignment_status.in_(
                [AssignmentStatus.INVITED.value, AssignmentStatus.ACCEPTED.value]
            ),
        )
        filters = [
            Project.investor_user_id == principal.user.id,
            Project.id.in_(member_subquery),
        ]
        if scoped_observer_ids:
            filters.append(Project.id.in_(scoped_observer_ids))
        stmt = stmt.where(or_(*filters))

    rows = (await session.execute(stmt)).all()
    return [_serialize_project_summary(proj, cat) for proj, cat in rows]


@router.get(
    "/projects/{project_id}",
    response_model=ProjectWorkspaceDetailDto,
    summary="Inspect Project Workspace (overview, members, budget summary, and lifecycle transitions)",
)
async def get_project_workspace(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectWorkspaceDetailDto:
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    category = await session.scalar(
        select(ProjectCategory).where(ProjectCategory.id == project.category_id)
    )
    assert category is not None
    return _serialize_project_workspace(project, category)


@router.post(
    "/projects/{project_id}/assignments",
    response_model=ProjectMemberDto,
    status_code=status.HTTP_201_CREATED,
    summary="Assign or invite a Verified Professional to a project role",
)
async def invite_verified_specialist_to_project(
    project_id: uuid.UUID,
    payload: InviteProjectSpecialistPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectMemberDto:
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    if project.investor_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="ASSIGNMENT_AUTHORITY_REQUIRED",
            message="Only the owning Investor or Operations team may assign specialists to a project.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    try:
        prof_user_id = uuid.UUID(payload.professional_user_id)
    except ValueError as exc:
        raise DPHAppException(
            code="INVALID_USER_ID",
            message="professional_user_id must be a valid UUID.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    await require_verified_professional(session, user_id=prof_user_id)

    existing = await session.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == prof_user_id,
            ProjectMember.assigned_role == payload.assigned_role,
        )
    )
    if existing:
        raise DPHAppException(
            code="SPECIALIST_ALREADY_ASSIGNED",
            message="This professional is already assigned to that role on the project.",
            status_code=status.HTTP_409_CONFLICT,
        )

    member = ProjectMember(
        project_id=project.id,
        user_id=prof_user_id,
        assigned_role=payload.assigned_role,
        assignment_status=AssignmentStatus.INVITED.value,
        scope_of_responsibility=payload.scope_of_responsibility.strip(),
        is_read_only=False,
        can_approve_payments=False,
        assigned_by_user_id=principal.user.id,
    )
    session.add(member)
    await session.flush()

    await record_audit_event(
        session,
        action="projects.specialist_invited",
        resource_type="project_member",
        resource_id=str(member.id),
        actor_user_id=principal.user.id,
        new_values={
            "project_id": str(project.id),
            "professional_user_id": str(prof_user_id),
            "assigned_role": member.assigned_role,
        },
        request=request,
    )
    await session.commit()

    return ProjectMemberDto(
        member_id=str(member.id),
        user_id=str(member.user_id),
        assigned_role=member.assigned_role,
        assignment_status=member.assignment_status,
        scope_of_responsibility=member.scope_of_responsibility,
        is_read_only=member.is_read_only,
        can_approve_payments=member.can_approve_payments,
        accepted_at=None,
    )


@router.post(
    "/projects/{project_id}/assignments/{member_id}/respond",
    response_model=ProjectMemberDto,
    summary="Assigned Verified Professional accepts or declines a project assignment",
)
async def respond_to_project_assignment(
    project_id: uuid.UUID,
    member_id: uuid.UUID,
    payload: RespondToAssignmentPayload,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.PROFESSIONAL)),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectMemberDto:
    await require_verified_professional(session, user_id=principal.user.id)

    member = await session.scalar(
        select(ProjectMember).where(
            ProjectMember.id == member_id,
            ProjectMember.project_id == project_id,
        )
    )
    if member is None or member.user_id != principal.user.id:
        raise DPHAppException(
            code="ASSIGNMENT_NOT_FOUND",
            message="Project assignment record not found for your account.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    now = datetime.now(timezone.utc)
    member.assignment_status = payload.decision
    member.accepted_at = now if payload.decision == AssignmentStatus.ACCEPTED.value else None

    await record_audit_event(
        session,
        action="projects.assignment_responded",
        resource_type="project_member",
        resource_id=str(member.id),
        actor_user_id=principal.user.id,
        new_values={"assignment_status": member.assignment_status},
        request=request,
    )
    await session.commit()

    return ProjectMemberDto(
        member_id=str(member.id),
        user_id=str(member.user_id),
        assigned_role=member.assigned_role,
        assignment_status=member.assignment_status,
        scope_of_responsibility=member.scope_of_responsibility,
        is_read_only=member.is_read_only,
        can_approve_payments=member.can_approve_payments,
        accepted_at=member.accepted_at.isoformat() if member.accepted_at else None,
    )


@router.post(
    "/projects/{project_id}/observers",
    response_model=ProjectMemberDto,
    status_code=status.HTTP_201_CREATED,
    summary="Owning Investor grants read-only Family Observer access to a specific project",
)
async def attach_family_observer_to_project(
    project_id: uuid.UUID,
    payload: GrantFamilyObserverRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_any_role(SystemRole.INVESTOR)),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectMemberDto:
    project = await verify_project_owning_investor(
        session, project_id=project_id, principal=principal
    )

    target_user = await session.scalar(
        select(User).where(
            User.email == payload.observer_email.strip().lower(),
            User.deleted_at.is_(None),
        )
    )
    if target_user is None:
        raise DPHAppException(
            code="OBSERVER_ACCOUNT_NOT_FOUND",
            message="Family member must register a DPH account first.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    observer_role = await session.scalar(
        select(Role).where(Role.slug == SystemRole.FAMILY_OBSERVER.value)
    )
    assert observer_role is not None

    existing_ur = await session.scalar(
        select(UserRole).where(
            UserRole.user_id == target_user.id,
            UserRole.role_id == observer_role.id,
            UserRole.scope_project_id == project.id,
        )
    )
    if existing_ur is None:
        session.add(
            UserRole(
                user_id=target_user.id,
                role_id=observer_role.id,
                scope_project_id=project.id,
                granted_by_user_id=principal.user.id,
            )
        )

    member = await session.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == target_user.id,
            ProjectMember.assigned_role == SystemRole.FAMILY_OBSERVER.value,
        )
    )
    now = datetime.now(timezone.utc)
    if member is None:
        member = ProjectMember(
            project_id=project.id,
            user_id=target_user.id,
            assigned_role=SystemRole.FAMILY_OBSERVER.value,
            assignment_status=AssignmentStatus.ACCEPTED.value,
            scope_of_responsibility="Strictly Read-Only Family Observer (Zero Financial or Contract Authority)",
            is_read_only=True,
            can_approve_payments=False,
            assigned_by_user_id=principal.user.id,
            accepted_at=now,
        )
        session.add(member)
        await session.flush()

    await record_audit_event(
        session,
        action="projects.family_observer_attached",
        resource_type="project",
        resource_id=str(project.id),
        actor_user_id=principal.user.id,
        new_values={"observer_user_id": str(target_user.id), "is_read_only": True},
        request=request,
    )
    await session.commit()

    return ProjectMemberDto(
        member_id=str(member.id),
        user_id=str(member.user_id),
        assigned_role=member.assigned_role,
        assignment_status=member.assignment_status,
        scope_of_responsibility=member.scope_of_responsibility,
        is_read_only=True,
        can_approve_payments=False,
        accepted_at=now.isoformat(),
    )
