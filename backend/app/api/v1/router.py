"""Version 1 API router aggregator (`/api/v1`)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.health import router as health_router
from app.modules.ai_assistant.router import router as ai_assistant_router
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.categories.router import router as categories_router
from app.modules.contracts.router import router as contracts_router
from app.modules.countries.router import router as countries_router
from app.modules.disputes.router import router as disputes_router
from app.modules.documents.router import router as documents_router
from app.modules.finance.router import router as finance_router
from app.modules.inspections.router import router as inspections_router
from app.modules.messaging.router import router as messaging_router
from app.modules.milestones.router import router as milestones_router
from app.modules.notifications.router import router as notifications_router
from app.modules.payments.router import router as payments_router
from app.modules.professionals.router import router as professionals_router
from app.modules.projects.router import router as projects_router
from app.modules.properties.router import router as properties_router
from app.modules.proposals.router import router as proposals_router
from app.modules.reviews.router import router as reviews_router
from app.modules.users.router import router as users_router
from app.modules.verification.router import router as verification_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(countries_router)
api_v1_router.include_router(categories_router)
api_v1_router.include_router(professionals_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(proposals_router)
api_v1_router.include_router(contracts_router)
api_v1_router.include_router(documents_router)
api_v1_router.include_router(properties_router)
api_v1_router.include_router(milestones_router)
api_v1_router.include_router(inspections_router)
api_v1_router.include_router(finance_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(messaging_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(disputes_router)
api_v1_router.include_router(reviews_router)
api_v1_router.include_router(ai_assistant_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(verification_router)
