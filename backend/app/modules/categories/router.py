"""Extensible Project Categories catalog and Admin category configuration API."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, require_any_role
from app.core.exceptions import DPHAppException
from app.core.roles import SystemRole
from app.models.projects import ProjectCategory
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Project Categories"])


class ProjectCategoryDto(BaseModel):
    id: str
    slug: str
    name: str
    description: str
    mvp_stage: str
    is_active: bool
    requirements_schema: dict[str, Any]


class CreateProjectCategoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=1500)
    mvp_stage: Literal["mvp_1", "mvp_2", "post_mvp", "expansion"] = "expansion"
    is_active: bool = True
    requirements_schema: dict[str, Any] = Field(default_factory=dict)


class UpdateProjectCategoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, min_length=10, max_length=1500)
    is_active: bool | None = None
    requirements_schema: dict[str, Any] | None = None


def _to_dto(cat: ProjectCategory) -> ProjectCategoryDto:
    return ProjectCategoryDto(
        id=str(cat.id),
        slug=cat.slug,
        name=cat.name,
        description=cat.description,
        mvp_stage=cat.mvp_stage,
        is_active=cat.is_active,
        requirements_schema=cat.requirements_schema,
    )


@router.get(
    "/categories",
    response_model=list[ProjectCategoryDto],
    summary="List project categories (active MVP categories by default)",
)
async def list_project_categories(
    include_inactive: bool = Query(default=False),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProjectCategoryDto]:
    stmt = select(ProjectCategory).order_by(ProjectCategory.mvp_stage, ProjectCategory.name)
    if not include_inactive:
        stmt = stmt.where(ProjectCategory.is_active.is_(True))
    cats = (await session.scalars(stmt)).all()
    return [_to_dto(c) for c in cats]


@router.post(
    "/admin/categories",
    response_model=ProjectCategoryDto,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new extensible project category (Admin / Operations Manager)",
)
async def create_project_category(
    payload: CreateProjectCategoryRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.OPERATIONS_MANAGER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectCategoryDto:
    existing = await session.scalar(
        select(ProjectCategory).where(ProjectCategory.slug == payload.slug)
    )
    if existing:
        raise DPHAppException(
            code="CATEGORY_SLUG_EXISTS",
            message=f"Project category '{payload.slug}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    cat = ProjectCategory(
        slug=payload.slug,
        name=payload.name.strip(),
        description=payload.description.strip(),
        mvp_stage=payload.mvp_stage,
        is_active=payload.is_active,
        requirements_schema=payload.requirements_schema,
    )
    session.add(cat)
    await session.flush()

    await record_audit_event(
        session,
        action="categories.created",
        resource_type="project_category",
        resource_id=str(cat.id),
        actor_user_id=principal.user.id,
        new_values={"slug": cat.slug, "is_active": cat.is_active},
        request=request,
    )
    await session.commit()
    return _to_dto(cat)


@router.patch(
    "/admin/categories/{slug}",
    response_model=ProjectCategoryDto,
    summary="Enable, disable, or update a project category configuration",
)
async def update_project_category(
    slug: str,
    payload: UpdateProjectCategoryRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.OPERATIONS_MANAGER,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectCategoryDto:
    cat = await session.scalar(select(ProjectCategory).where(ProjectCategory.slug == slug))
    if cat is None:
        raise DPHAppException(
            code="CATEGORY_NOT_FOUND",
            message=f"Project category '{slug}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    updates = payload.model_dump(exclude_none=True)
    for k, v in updates.items():
        setattr(cat, k, v)

    await record_audit_event(
        session,
        action="categories.updated",
        resource_type="project_category",
        resource_id=str(cat.id),
        actor_user_id=principal.user.id,
        new_values=updates,
        request=request,
    )
    await session.commit()
    return _to_dto(cat)
