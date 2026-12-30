"""Aggregate model imports so Alembic sees every table on Base.metadata."""

from app.modules.assistant.models import AiUsageEvent, Conversation, Message, MessageSource
from app.modules.audit.models import AuditLog
from app.modules.auth.models import RefreshToken
from app.modules.billing.models import (
    CreditPack,
    CreditTransaction,
    CreditWallet,
    Invoice,
    Payment,
    PaymentWebhookEvent,
    Plan,
    PlanFeature,
    Subscription,
)
from app.modules.capabilities.models import Connector, KnowledgeArticle
from app.modules.copilot.models import Mission, MissionStep
from app.modules.cv.models import (
    CoverLetter,
    Resume,
    ResumeCollaborator,
    ResumeComment,
    ResumeVersion,
)
from app.modules.dashboards.models import Dashboard, DashboardDataset, DashboardKpi
from app.modules.deliverables.models import (
    Deliverable,
    DeliverableSource,
    DeliverableVersion,
)
from app.modules.documents.models import Collection, Document, DocumentChunk, DocumentVersion
from app.modules.marketplace.models import MarketplaceInstallation, MarketplaceListing
from app.modules.notifications.models import Notification
from app.modules.organizations.models import Membership, Organization
from app.modules.reports.models import Report, ReportRun
from app.modules.tasks.models import Task, TaskComment
from app.modules.users.models import User
from app.modules.workflows.models import WorkflowDefinition, WorkflowRun

__all__ = [
    "AiUsageEvent",
    "AuditLog",
    "Collection",
    "Connector",
    "Conversation",
    "CoverLetter",
    "CreditPack",
    "CreditTransaction",
    "CreditWallet",
    "Dashboard",
    "DashboardDataset",
    "DashboardKpi",
    "Deliverable",
    "DeliverableSource",
    "DeliverableVersion",
    "Document",
    "DocumentChunk",
    "DocumentVersion",
    "Invoice",
    "KnowledgeArticle",
    "MarketplaceInstallation",
    "MarketplaceListing",
    "Membership",
    "Message",
    "MessageSource",
    "Mission",
    "MissionStep",
    "Notification",
    "Organization",
    "Payment",
    "PaymentWebhookEvent",
    "Plan",
    "PlanFeature",
    "RefreshToken",
    "Report",
    "ReportRun",
    "Resume",
    "ResumeCollaborator",
    "ResumeComment",
    "ResumeVersion",
    "Subscription",
    "Task",
    "TaskComment",
    "User",
    "WorkflowDefinition",
    "WorkflowRun",
]
