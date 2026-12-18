"""Object-level (BOLA/IDOR) project authorization, Verified Professional checks, and lifecycle transitions."""

from __future__ import annotations

import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import AuthenticatedPrincipal
from app.core.exceptions import DPHAppException
from app.core.roles import ADMIN_PORTAL_ROLES, SystemRole
from app.models.identity import ProfessionalProfile, VerificationStatus
from app.models.projects import (
    AssignmentStatus,
    Project,
    ProjectMember,
    ProjectStatusTransition,
)

MONEY_QUANT = Decimal("0.0001")
ADMIN_SLUGS = frozenset(r.value for r in ADMIN_PORTAL_ROLES)


def parse_positive_decimal_money(value: str | Decimal, field_name: str, allow_zero: bool = False) -> Decimal:
    """Parse and quantize monetary Decimal to 4 decimal places without floating-point intermediates."""
    if isinstance(value, float):
        raise DPHAppException(
            code="FLOATING_POINT_MONEY_PROHIBITED",
            message=f"Field '{field_name}' must be supplied as a decimal string, never a float.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    try:
        dec = Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        raise DPHAppException(
            code="INVALID_DECIMAL_AMOUNT",
            message=f"Field '{field_name}' is not a valid decimal monetary amount.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    if allow_zero and dec < Decimal("0.0000"):
        raise DPHAppException(
            code="NEGATIVE_AMOUNT_PROHIBITED",
            message=f"Field '{field_name}' cannot be negative.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if not allow_zero and dec <= Decimal("0.0000"):
        raise DPHAppException(
            code="NON_POSITIVE_AMOUNT_PROHIBITED",
            message=f"Field '{field_name}' must be strictly greater than zero.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return dec


def format_decimal_4(value: Decimal) -> str:
    return f"{Decimal(value).quantize(MONEY_QUANT):.4f}"


async def load_project_with_relations(session: AsyncSession, project_id: uuid.UUID) -> Project:
    project = await session.scalar(
        select(Project)
        .where(Project.id == project_id)
        .options(
            selectinload(Project.location),
            selectinload(Project.members),
            selectinload(Project.status_transitions),
            selectinload(Project.budget),
        )
    )
    if project is None:
        raise DPHAppException(
            code="PROJECT_NOT_FOUND",
            message="Project not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return project


async def verify_project_read_access(
    session: AsyncSession,
    *,
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal,
) -> Project:
    """Enforce object-level read access for Investor owner, Admin/Ops, assigned members, or scoped Family Observer."""
    project = await load_project_with_relations(session, project_id)

    if project.investor_user_id == principal.user.id:
        return project

    if principal.roles & ADMIN_SLUGS:
        return project

    scoped_observer_ids = {
        pid for role_slug, pid in principal.project_scoped_roles
        if role_slug == SystemRole.FAMILY_OBSERVER.value
    }
    if project.id in scoped_observer_ids:
        return project

    is_active_member = any(
        m.user_id == principal.user.id
        and m.assignment_status in {AssignmentStatus.INVITED.value, AssignmentStatus.ACCEPTED.value}
        for m in project.members
    )
    if is_active_member:
        return project

    raise DPHAppException(
        code="PROJECT_ACCESS_DENIED",
        message="You do not have permission to view this project.",
        status_code=status.HTTP_403_FORBIDDEN,
    )


async def verify_project_write_access(
    session: AsyncSession,
    *,
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal,
) -> Project:
    """Enforce project-level write access (blocks global or project-scoped Family Observers)."""
    if principal.is_strictly_read_only:
        raise DPHAppException(
            code="FAMILY_OBSERVER_READ_ONLY",
            message="Family Observers have strictly read-only access and cannot modify project records.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    project = await verify_project_read_access(
        session, project_id=project_id, principal=principal
    )
    if project.investor_user_id == principal.user.id or (principal.roles & ADMIN_SLUGS):
        return project

    is_writable_member = any(
        m.user_id == principal.user.id
        and not m.is_read_only
        and m.assignment_status in {AssignmentStatus.INVITED.value, AssignmentStatus.ACCEPTED.value}
        for m in project.members
    )
    if is_writable_member:
        return project

    raise DPHAppException(
        code="FAMILY_OBSERVER_READ_ONLY",
        message="Your access on this project is strictly read-only.",
        status_code=status.HTTP_403_FORBIDDEN,
    )


async def verify_project_owning_investor(
    session: AsyncSession,
    *,
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal,
) -> Project:
    """Enforce that the caller is the project's owning Investor (blocks Family Observers and non-owners)."""
    if principal.is_strictly_read_only:
        raise DPHAppException(
            code="FAMILY_OBSERVER_READ_ONLY",
            message="Family Observers have strictly read-only access and cannot authorize project decisions.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    project = await load_project_with_relations(session, project_id)
    if project.investor_user_id != principal.user.id:
        raise DPHAppException(
            code="INVESTOR_OWNERSHIP_REQUIRED",
            message="Only the project's owning Investor can authorize this decision.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return project


async def require_verified_professional(
    session: AsyncSession, *, user_id: uuid.UUID
) -> ProfessionalProfile:
    """Verify the user holds an Officer-approved (`verified`) ProfessionalProfile."""
    prof = await session.scalar(
        select(ProfessionalProfile).where(ProfessionalProfile.user_id == user_id)
    )
    if prof is None or prof.verification_status != VerificationStatus.VERIFIED.value:
        raise DPHAppException(
            code="PROFESSIONAL_NOT_VERIFIED",
            message=(
                "Only professionals whose credentials and licences have been verified by a "
                "DPH Verification Officer may access project bidding or accept assignments."
            ),
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return prof


def append_project_transition(
    session: AsyncSession,
    *,
    project: Project,
    to_status: str,
    actor_user_id: uuid.UUID | None,
    notes: str,
) -> None:
    """Mutate project.status and append an immutable ProjectStatusTransition record."""
    prev = project.status
    project.status = to_status
    session.add(
        ProjectStatusTransition(
            project_id=project.id,
            actor_user_id=actor_user_id,
            from_status=prev,
            to_status=to_status,
            notes_or_evidence=notes,
        )
    )
