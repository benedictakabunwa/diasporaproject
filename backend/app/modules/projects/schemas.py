"""Pydantic v2 schemas for Project Requests, Projects, Assignments, and Lifecycle Transitions."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CreateProjectRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_slug: str = Field(min_length=3, max_length=64)
    country_iso: str = Field(default="NG", min_length=2, max_length=2)
    state_code: str = Field(min_length=2, max_length=16)
    city_or_locality: str = Field(min_length=2, max_length=120)
    address_or_plot_hint: str | None = Field(default=None, max_length=255)
    title: str = Field(min_length=5, max_length=180)
    scope_summary: str = Field(min_length=15, max_length=4000)
    specific_requirements: dict[str, Any] = Field(default_factory=dict)
    estimated_budget_amount: str = Field(
        description="Exact decimal string, e.g. '45000000.0000'. Never supply floating-point numbers."
    )
    currency_code: str = Field(default="NGN", min_length=3, max_length=3)
    desired_timeline_months: int | None = Field(default=None, ge=1, le=120)


class AdminReviewProjectRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve_and_open_project", "reject"]
    review_notes: str = Field(min_length=5, max_length=2000)


class ProjectRequestDto(BaseModel):
    id: str
    investor_user_id: str
    category_slug: str
    category_name: str
    country_iso: str
    state_code: str
    city_or_locality: str
    title: str
    scope_summary: str
    specific_requirements: dict[str, Any]
    estimated_budget_amount: str
    currency_code: str
    desired_timeline_months: int | None
    status: str
    review_notes: str | None
    converted_project_id: str | None = None
    created_at: str


class ProjectLocationDto(BaseModel):
    country_iso: str
    state_code: str
    city_or_locality: str
    address_or_plot_hint: str | None


class ProjectMemberDto(BaseModel):
    member_id: str
    user_id: str
    assigned_role: str
    assignment_status: str
    scope_of_responsibility: str
    is_read_only: bool
    can_approve_payments: bool
    accepted_at: str | None


class ProjectTransitionDto(BaseModel):
    from_status: str | None
    to_status: str
    notes_or_evidence: str
    created_at: str


class ProjectSummaryDto(BaseModel):
    project_id: str
    project_code: str
    investor_user_id: str
    category_slug: str
    category_name: str
    country_iso: str
    currency_code: str
    title: str
    description: str
    status: str
    baseline_budget_amount: str | None
    committed_budget_amount: str | None
    location: ProjectLocationDto | None
    created_at: str


class ProjectWorkspaceDetailDto(ProjectSummaryDto):
    members: list[ProjectMemberDto]
    transitions: list[ProjectTransitionDto]


class InviteProjectSpecialistPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    professional_user_id: str
    assigned_role: Literal[
        "project_manager",
        "contractor",
        "property_lawyer",
        "land_surveyor",
        "architect",
        "engineer",
        "quantity_surveyor",
        "independent_inspector",
    ]
    scope_of_responsibility: str = Field(min_length=5, max_length=1000)


class RespondToAssignmentPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accepted", "declined"]
