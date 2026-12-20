"""Real-Data Dashboard Analytics API (Section 14 & Section 18 #21).

STRICT POLICY: Every metric returned here is computed directly from persisted
database records via SQL aggregations. Fabricated or hardcoded metrics are prohibited.
"""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.deps import AuthenticatedPrincipal, get_current_principal, require_any_role
from app.core.roles import SystemRole
from app.models.communication import Dispute, DisputeStatus
from app.models.execution import Inspection, MilestoneStatus, ProjectMilestone
from app.models.finance import (
    PaymentInstruction,
    PaymentInstructionStatus,
    Reconciliation,
    ReconciliationStatus,
)
from app.models.identity import User, VerificationRequest, VerificationStatus
from app.models.projects import (
    AssignmentStatus,
    Project,
    ProjectBudget,
    ProjectLifecycleStatus,
    ProjectMember,
    ProjectProposal,
    ProposalStatus,
)

router = APIRouter(prefix="/analytics", tags=["Real-Data Dashboards & Analytics"])


class InvestorDashboardAnalyticsDto(BaseModel):
    active_projects_count: int
    completed_projects_count: int
    awaiting_approval_projects_count: int
    disputed_projects_count: int
    milestones_awaiting_investor_approval: int
    approved_budget_totals_by_currency: dict[str, str]
    open_disputes_count: int
    is_real_data: bool = True


class ProfessionalDashboardAnalyticsDto(BaseModel):
    assigned_projects_count: int
    submitted_proposals_count: int
    accepted_proposals_count: int
    pending_inspections_count: int
    milestones_submitted_count: int
    is_real_data: bool = True


class AdminDashboardAnalyticsDto(BaseModel):
    total_active_users: int
    verified_professionals_count: int
    pending_verification_requests: int
    active_projects_count: int
    completed_projects_count: int
    disputed_or_on_hold_projects: int
    pending_inspections_count: int
    open_disputes_count: int
    reconciliation_exceptions_count: int
    payment_instructions_submitted_count: int
    is_real_data: bool = True


@router.get(
    "/investor/dashboard",
    response_model=InvestorDashboardAnalyticsDto,
    summary="Real-data KPIs for the Investor Dashboard",
)
async def get_investor_dashboard_analytics(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InvestorDashboardAnalyticsDto:
    uid = principal.user.id
    projects = (
        await session.scalars(select(Project).where(Project.investor_user_id == uid))
    ).all()
    project_ids = [p.id for p in projects]

    active_count = sum(1 for p in projects if p.status == ProjectLifecycleStatus.ACTIVE.value)
    completed_count = sum(1 for p in projects if p.status == ProjectLifecycleStatus.COMPLETED.value)
    awaiting_count = sum(
        1
        for p in projects
        if p.status
        in {
            ProjectLifecycleStatus.AWAITING_APPROVAL.value,
            ProjectLifecycleStatus.AWAITING_MILESTONE_APPROVAL.value,
            ProjectLifecycleStatus.PROPOSAL_RECEIVED.value,
        }
    )
    disputed_count = sum(1 for p in projects if p.status == ProjectLifecycleStatus.DISPUTED.value)

    ms_awaiting = 0
    open_disputes = 0
    totals_by_curr: dict[str, Decimal] = {}

    if project_ids:
        ms_awaiting = int(
            (
                await session.scalar(
                    select(func.count(ProjectMilestone.id)).where(
                        ProjectMilestone.project_id.in_(project_ids),
                        ProjectMilestone.status == MilestoneStatus.INSPECTION_APPROVED.value,
                    )
                )
            )
            or 0
        )
        open_disputes = int(
            (
                await session.scalar(
                    select(func.count(Dispute.id)).where(
                        Dispute.project_id.in_(project_ids),
                        Dispute.status.notin_(
                            [DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value]
                        ),
                    )
                )
            )
            or 0
        )
        budgets = (
            await session.scalars(
                select(ProjectBudget).where(ProjectBudget.project_id.in_(project_ids))
            )
        ).all()
        for b in budgets:
            totals_by_curr[b.currency_code] = (
                totals_by_curr.get(b.currency_code, Decimal("0.0000"))
                + b.baseline_ceiling_amount
            )

    return InvestorDashboardAnalyticsDto(
        active_projects_count=active_count,
        completed_projects_count=completed_count,
        awaiting_approval_projects_count=awaiting_count,
        disputed_projects_count=disputed_count,
        milestones_awaiting_investor_approval=ms_awaiting,
        approved_budget_totals_by_currency={
            k: str(v.quantize(Decimal("0.0000"))) for k, v in totals_by_curr.items()
        },
        open_disputes_count=open_disputes,
    )


@router.get(
    "/professional/dashboard",
    response_model=ProfessionalDashboardAnalyticsDto,
    summary="Real-data KPIs for the Professional Dashboard",
)
async def get_professional_dashboard_analytics(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProfessionalDashboardAnalyticsDto:
    uid = principal.user.id
    assigned_count = int(
        (
            await session.scalar(
                select(func.count(ProjectMember.id)).where(
                    ProjectMember.user_id == uid,
                    ProjectMember.assignment_status == AssignmentStatus.ACCEPTED.value,
                )
            )
        )
        or 0
    )
    proposals = (
        await session.scalars(
            select(ProjectProposal).where(ProjectProposal.submitted_by_user_id == uid)
        )
    ).all()
    accepted_props = sum(1 for p in proposals if p.status == ProposalStatus.ACCEPTED.value)

    pending_inspections = int(
        (
            await session.scalar(
                select(func.count(Inspection.id)).where(
                    Inspection.inspector_user_id == uid,
                    Inspection.overall_outcome == "pending",
                )
            )
        )
        or 0
    )
    ms_submitted = int(
        (
            await session.scalar(
                select(func.count(ProjectMilestone.id)).where(
                    ProjectMilestone.last_submitted_by_user_id == uid,
                )
            )
        )
        or 0
    )

    return ProfessionalDashboardAnalyticsDto(
        assigned_projects_count=assigned_count,
        submitted_proposals_count=len(proposals),
        accepted_proposals_count=accepted_props,
        pending_inspections_count=pending_inspections,
        milestones_submitted_count=ms_submitted,
    )


@router.get(
    "/admin/dashboard",
    response_model=AdminDashboardAnalyticsDto,
    summary="Real-data KPIs for the Administration & Operations Command Centre",
)
async def get_admin_dashboard_analytics(
    _principal: AuthenticatedPrincipal = Depends(
        require_any_role(
            SystemRole.VERIFICATION_OFFICER,
            SystemRole.OPERATIONS_MANAGER,
            SystemRole.FINANCE_OFFICER,
            SystemRole.COMPLIANCE_OFFICER,
            SystemRole.CUSTOMER_SUPPORT,
            SystemRole.ADMINISTRATOR,
            SystemRole.SUPER_ADMINISTRATOR,
        )
    ),
    session: AsyncSession = Depends(get_db_session),
) -> AdminDashboardAnalyticsDto:
    total_users = int(
        (await session.scalar(select(func.count(User.id)).where(User.deleted_at.is_(None)))) or 0
    )
    verified_pros = int(
        (
            await session.scalar(
                select(func.count(VerificationRequest.id)).where(
                    VerificationRequest.subject_type == "professional",
                    VerificationRequest.status == VerificationStatus.VERIFIED.value,
                )
            )
        )
        or 0
    )
    pending_ver = int(
        (
            await session.scalar(
                select(func.count(VerificationRequest.id)).where(
                    VerificationRequest.status.in_(
                        [VerificationStatus.SUBMITTED.value, VerificationStatus.UNDER_REVIEW.value]
                    )
                )
            )
        )
        or 0
    )
    active_proj = int(
        (
            await session.scalar(
                select(func.count(Project.id)).where(
                    Project.status == ProjectLifecycleStatus.ACTIVE.value
                )
            )
        )
        or 0
    )
    completed_proj = int(
        (
            await session.scalar(
                select(func.count(Project.id)).where(
                    Project.status == ProjectLifecycleStatus.COMPLETED.value
                )
            )
        )
        or 0
    )
    intervention_proj = int(
        (
            await session.scalar(
                select(func.count(Project.id)).where(
                    Project.status.in_(
                        [ProjectLifecycleStatus.DISPUTED.value, ProjectLifecycleStatus.ON_HOLD.value]
                    )
                )
            )
        )
        or 0
    )
    pending_insp = int(
        (
            await session.scalar(
                select(func.count(Inspection.id)).where(Inspection.overall_outcome == "pending")
            )
        )
        or 0
    )
    open_disputes = int(
        (
            await session.scalar(
                select(func.count(Dispute.id)).where(
                    Dispute.status.notin_(
                        [DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value]
                    )
                )
            )
        )
        or 0
    )
    recon_exceptions = int(
        (
            await session.scalar(
                select(func.count(Reconciliation.id)).where(
                    Reconciliation.status == ReconciliationStatus.EXCEPTION_FLAGGED.value
                )
            )
        )
        or 0
    )
    submitted_pis = int(
        (
            await session.scalar(
                select(func.count(PaymentInstruction.id)).where(
                    PaymentInstruction.status == PaymentInstructionStatus.INSTRUCTION_SUBMITTED.value
                )
            )
        )
        or 0
    )

    return AdminDashboardAnalyticsDto(
        total_active_users=total_users,
        verified_professionals_count=verified_pros,
        pending_verification_requests=pending_ver,
        active_projects_count=active_proj,
        completed_projects_count=completed_proj,
        disputed_or_on_hold_projects=intervention_proj,
        pending_inspections_count=pending_insp,
        open_disputes_count=open_disputes,
        reconciliation_exceptions_count=recon_exceptions,
        payment_instructions_submitted_count=submitted_pis,
    )
