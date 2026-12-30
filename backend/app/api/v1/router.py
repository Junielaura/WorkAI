from fastapi import APIRouter

from app.modules.admin.router import router as admin_router
from app.modules.assistant.router import router as assistant_router
from app.modules.auth.router import router as auth_router
from app.modules.billing.router import public_router as billing_public_router
from app.modules.billing.router import public_router as plans_router
from app.modules.billing.router import router as billing_router
from app.modules.capabilities.router import (
    activity_router,
    connectors_router,
    knowledge_router,
)
from app.modules.capabilities.router import (
    public_router as capabilities_public_router,
)
from app.modules.capabilities.router import (
    router as capabilities_router,
)
from app.modules.copilot.router import router as copilot_router
from app.modules.cv.router import router as cv_router
from app.modules.dashboards.router import router as dashboards_router
from app.modules.deliverables.router import router as deliverables_router
from app.modules.documents.router import collections_router
from app.modules.marketplace.router import router as marketplace_router
from app.modules.documents.router import router as documents_router
from app.modules.notifications.router import router as notifications_router
from app.modules.organizations.router import router as organizations_router
from app.modules.reports.router import router as reports_router
from app.modules.tasks.router import router as tasks_router
from app.modules.users.router import router as users_router
from app.modules.workflows.router import router as workflows_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(plans_router, prefix="/plans", tags=["billing"])
api_router.include_router(billing_public_router, prefix="/billing", tags=["billing"])
api_router.include_router(billing_router, prefix="/billing", tags=["billing"])
api_router.include_router(users_router, prefix="/users", tags=["users"])
api_router.include_router(organizations_router, prefix="/organizations", tags=["organizations"])
api_router.include_router(documents_router, prefix="/documents", tags=["documents"])
api_router.include_router(
    collections_router, prefix="/collections", tags=["collections"]
)
api_router.include_router(assistant_router, prefix="/assistant", tags=["assistant"])
api_router.include_router(copilot_router, prefix="/copilot", tags=["copilot"])
api_router.include_router(cv_router, prefix="/cv", tags=["cv"])
api_router.include_router(
    deliverables_router, prefix="/deliverables", tags=["deliverables"]
)
api_router.include_router(dashboards_router, prefix="/dashboards", tags=["dashboards"])
api_router.include_router(reports_router, prefix="/reports", tags=["reports"])
api_router.include_router(
    notifications_router, prefix="/notifications", tags=["notifications"]
)
api_router.include_router(tasks_router, prefix="/tasks", tags=["tasks"])
api_router.include_router(
    capabilities_public_router, prefix="/capabilities", tags=["capabilities"]
)
api_router.include_router(
    capabilities_router, prefix="/capabilities", tags=["capabilities"]
)
api_router.include_router(knowledge_router, prefix="/knowledge", tags=["knowledge"])
api_router.include_router(
    marketplace_router, prefix="/marketplace", tags=["marketplace"]
)
api_router.include_router(connectors_router, prefix="/connectors", tags=["connectors"])
api_router.include_router(activity_router, prefix="/activity", tags=["activity"])
api_router.include_router(workflows_router, prefix="/workflows", tags=["workflows"])
