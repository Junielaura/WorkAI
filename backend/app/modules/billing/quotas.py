from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import QuotaExceededError
from app.modules.billing.service import plan_feature_limit
from app.modules.dashboards.models import Dashboard
from app.modules.deliverables.models import DeliverableVersion
from app.modules.documents.models import Document, DocumentVersion
from app.modules.organizations.models import Membership
from app.modules.reports.models import Report
from app.modules.workflows.models import WorkflowRun


def _period_start() -> datetime:
    now = datetime.now(UTC)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def used_for(db: Session, organization_id: uuid.UUID, key: str) -> int:
    if key == "documents":
        return int(
            db.execute(
                select(func.count())
                .select_from(Document)
                .where(Document.organization_id == organization_id)
            ).scalar_one()
        )
    if key == "dashboards":
        return int(
            db.execute(
                select(func.count())
                .select_from(Dashboard)
                .where(Dashboard.organization_id == organization_id)
            ).scalar_one()
        )
    if key == "reports":
        return int(
            db.execute(
                select(func.count())
                .select_from(Report)
                .where(Report.organization_id == organization_id)
            ).scalar_one()
        )
    if key == "members":
        return int(
            db.execute(
                select(func.count())
                .select_from(Membership)
                .where(Membership.organization_id == organization_id)
            ).scalar_one()
        )
    if key == "workflow_runs":
        return int(
            db.execute(
                select(func.count())
                .select_from(WorkflowRun)
                .where(
                    WorkflowRun.organization_id == organization_id,
                    WorkflowRun.created_at >= _period_start(),
                )
            ).scalar_one()
        )
    if key == "storage_bytes":
        document_bytes = db.execute(
            select(func.coalesce(func.sum(DocumentVersion.size_bytes), 0))
            .join(Document, DocumentVersion.document_id == Document.id)
            .where(Document.organization_id == organization_id)
        ).scalar_one()
        deliverable_bytes = db.execute(
            select(func.coalesce(func.sum(DeliverableVersion.size_bytes), 0))
            .where(DeliverableVersion.organization_id == organization_id)
        ).scalar_one()
        return int(document_bytes) + int(deliverable_bytes)
    return 0


def plan_limit(db: Session, organization_id: uuid.UUID, key: str) -> int | None:
    return plan_feature_limit(db, organization_id, key)


def _labels(key: str) -> tuple[str, str]:
    return {
        "documents": ("documents", "documents"),
        "dashboards": ("tableaux de bord", "tableaux de bord"),
        "reports": ("rapports", "rapports"),
        "members": ("membres", "membres"),
        "workflow_runs": ("exécutions de workflow", "exécutions"),
        "storage_bytes": ("octets de stockage", "octets"),
    }.get(key, (key, key))


def check_quota(
    db: Session,
    organization_id: uuid.UUID,
    key: str,
    delta: int = 1,
) -> None:
    limit = plan_limit(db, organization_id, key)
    if limit is None:
        return
    used = used_for(db, organization_id, key)
    if used + delta > limit:
        label, unit = _labels(key)
        over_quota = used > limit
        if over_quota:
            message = (
                f"Votre compte dépasse le quota de {label} ({used}/{limit} {unit}). "
                "La consultation et l'export restent disponibles, mais les nouvelles "
                "créations et les téléversements sont bloqués jusqu'au changement "
                "d'offre ou à la libération de l'espace."
            )
        else:
            message = (
                f"Quota de {label} dépassé ({used}/{limit} {unit}). "
                "Passez à une offre supérieure."
            )
        raise QuotaExceededError(
            message,
            details={
                "key": key,
                "used": used,
                "limit": limit,
                "delta": delta,
                "over_quota": over_quota,
            },
        )
