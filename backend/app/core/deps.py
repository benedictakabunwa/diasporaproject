"""FastAPI Authentication & Role-Based Access Control (RBAC) enforcement dependencies.

All permissions are enforced at the backend API layer (never merely by hiding UI buttons).
Family Observers are strictly blocked from mutating endpoints, financial authorizations,
and administrative workflows.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import DPHAppException
from app.core.roles import ADMIN_PORTAL_ROLES, READ_ONLY_ROLES, SystemRole
from app.core.security import decode_signed_jwt
from app.models.foundation import Role
from app.models.identity import AccountStatus, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Resolved authenticated user and authoritative role set from the database."""

    user: User
    roles: frozenset[str]
    project_scoped_roles: tuple[tuple[str, uuid.UUID], ...]

    @property
    def is_strictly_read_only(self) -> bool:
        """True if the user's only active roles are read-only (e.g. `family_observer`)."""
        if not self.roles and self.project_scoped_roles:
            return all(
                r in {role.value for role in READ_ONLY_ROLES}
                for r, _ in self.project_scoped_roles
            )
        if not self.roles:
            return True
        return all(r in {role.value for role in READ_ONLY_ROLES} for r in self.roles)


async def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
) -> AuthenticatedPrincipal:
    """Validate Bearer JWT and load live User + Role assignments from PostgreSQL."""
    if credentials is None or not credentials.credentials:
        raise DPHAppException(
            code="AUTHENTICATION_REQUIRED",
            message="Valid Bearer access token is required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        payload = decode_signed_jwt(credentials.credentials, expected_type="access")
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise DPHAppException(
            code="INVALID_ACCESS_TOKEN",
            message="Access token is invalid or expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = await session.scalar(
        select(User).where(User.id == user_id, User.deleted_at.is_(None))
    )
    if user is None:
        raise DPHAppException(
            code="USER_NOT_FOUND",
            message="Authenticated user account no longer exists.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if user.account_status != AccountStatus.ACTIVE.value:
        raise DPHAppException(
            code="ACCOUNT_NOT_ACTIVE",
            message=f"User account is currently {user.account_status}.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    rows = (
        await session.execute(
            select(Role.slug, UserRole.scope_project_id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
        )
    ).all()

    global_roles = frozenset(slug for slug, project_id in rows if project_id is None)
    scoped_roles = tuple((slug, project_id) for slug, project_id in rows if project_id is not None)

    return AuthenticatedPrincipal(
        user=user,
        roles=global_roles,
        project_scoped_roles=scoped_roles,
    )


async def require_write_capable_principal(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> AuthenticatedPrincipal:
    """Reject read-only roles (specifically `family_observer`) from mutating operations."""
    if principal.is_strictly_read_only:
        raise DPHAppException(
            code="FAMILY_OBSERVER_READ_ONLY",
            message="Family Observers have strictly read-only access and cannot modify data or authorize actions.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return principal


def require_any_role(*allowed_roles: SystemRole):
    """Dependency factory enforcing that the principal holds at least one allowed global role."""

    allowed_slugs = frozenset(r.value for r in allowed_roles)

    async def _dependency(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),
    ) -> AuthenticatedPrincipal:
        if not (principal.roles & allowed_slugs):
            raise DPHAppException(
                code="INSUFFICIENT_ROLE_PERMISSIONS",
                message="Your account does not hold the required role for this operation.",
                status_code=status.HTTP_403_FORBIDDEN,
                details={"required_any_of": sorted(allowed_slugs)},
            )
        return principal

    return _dependency


require_verification_reviewer = require_any_role(
    SystemRole.VERIFICATION_OFFICER,
    SystemRole.COMPLIANCE_OFFICER,
    SystemRole.ADMINISTRATOR,
    SystemRole.SUPER_ADMINISTRATOR,
)

require_admin_portal_access = require_any_role(*ADMIN_PORTAL_ROLES)
