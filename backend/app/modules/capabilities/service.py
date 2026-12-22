import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.audit.models import AuditLog
from app.modules.capabilities.models import Connector, KnowledgeArticle

MARKETPLACE: tuple[dict[str, Any], ...] = (
    {
        "id": "monthly-committee",
        "name": "Comité mensuel",
        "description": "Crée la tâche de préparation et notifie l'équipe.",
        "category": "Gouvernance",
        "steps": [
            {
                "type": "create_task",
                "config": {"title": "Compiler les KPI du mois", "priority": "high"},
            },
            {
                "type": "notification",
                "config": {
                    "title": "Comité mensuel prêt",
                    "body": "Les éléments du comité ont été préparés.",
                },
            },
        ],
    },
    {
        "id": "invoice-review",
        "name": "Revue des factures",
        "description": "Crée une tâche de contrôle des factures fournisseurs.",
        "category": "Finance",
        "steps": [
            {
                "type": "create_task",
                "config": {"title": "Contrôler les factures du mois", "priority": "medium"},
            }
        ],
    },
    {
        "id": "weekly-digest",
        "name": "Digest hebdomadaire",
        "description": "Envoie un rappel pour préparer le rapport hebdomadaire.",
        "category": "Reporting",
        "steps": [
            {
                "type": "notification",
                "config": {
                    "title": "Rapport hebdomadaire",
                    "body": "Pensez à générer et valider le rapport de la semaine.",
                },
            }
        ],
    },
)


def get_article(
    db: Session, *, organization_id: uuid.UUID, article_id: uuid.UUID
) -> KnowledgeArticle:
    article = db.get(KnowledgeArticle, article_id)
    if article is None or article.organization_id != organization_id:
        raise NotFoundError("Knowledge article not found")
    return article


def list_articles(
    db: Session,
    *,
    organization_id: uuid.UUID,
    q: str | None = None,
    tag: str | None = None,
    status: str | None = None,
) -> tuple[list[KnowledgeArticle], int]:
    filters: list[Any] = [KnowledgeArticle.organization_id == organization_id]
    if status:
        filters.append(KnowledgeArticle.status == status)
    if q:
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(KnowledgeArticle.title.ilike(pattern), KnowledgeArticle.body.ilike(pattern))
        )
    total = (
        db.execute(select(func.count()).select_from(KnowledgeArticle).where(*filters))
        .scalar_one()
    )
    items = list(
        db.execute(
            select(KnowledgeArticle)
            .where(*filters)
            .order_by(KnowledgeArticle.updated_at.desc())
        )
        .scalars()
        .all()
    )
    if tag:
        items = [item for item in items if tag in (item.tags or [])]
        total = len(items)
    return items, int(total)


def create_article(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    data: dict[str, Any],
) -> KnowledgeArticle:
    article = KnowledgeArticle(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        **data,
    )
    db.add(article)
    db.flush()
    return article


def update_article(
    db: Session, article: KnowledgeArticle, *, user_id: uuid.UUID, data: dict[str, Any]
) -> KnowledgeArticle:
    for key, value in data.items():
        setattr(article, key, value)
    article.updated_by = user_id
    db.flush()
    return article


def list_connectors(db: Session, organization_id: uuid.UUID) -> list[Connector]:
    return list(
        db.execute(
            select(Connector)
            .where(Connector.organization_id == organization_id)
            .order_by(Connector.created_at.desc())
        )
        .scalars()
        .all()
    )


def get_connector(
    db: Session, *, organization_id: uuid.UUID, connector_id: uuid.UUID
) -> Connector:
    connector = db.get(Connector, connector_id)
    if connector is None or connector.organization_id != organization_id:
        raise NotFoundError("Connector not found")
    return connector


def activity(
    db: Session,
    *,
    organization_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[AuditLog], int]:
    filters = [AuditLog.organization_id == organization_id]
    total = (
        db.execute(select(func.count()).select_from(AuditLog).where(*filters))
        .scalar_one()
    )
    items = list(
        db.execute(
            select(AuditLog)
            .where(*filters)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return items, int(total)
