import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.notifications.models import Notification


def create(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    kind: str,
    title: str,
    body: str,
    resource_type: str | None = None,
    resource_id: str | None = None,
) -> Notification:
    notification = Notification(
        organization_id=organization_id,
        user_id=user_id,
        kind=kind,
        title=title[:255],
        body=body,
        resource_type=resource_type,
        resource_id=resource_id,
    )
    db.add(notification)
    db.flush()
    return notification


def list_notifications(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    unread_only: bool = False,
    limit: int = 50,
) -> list[Notification]:
    filters = [
        Notification.organization_id == organization_id,
        Notification.user_id == user_id,
    ]
    if unread_only:
        filters.append(Notification.read_at.is_(None))
    return list(
        db.execute(
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def get_notification(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> Notification:
    notification = db.get(Notification, notification_id)
    if (
        notification is None
        or notification.organization_id != organization_id
        or notification.user_id != user_id
    ):
        raise NotFoundError("Notification not found")
    return notification


def mark_read(db: Session, notification: Notification) -> Notification:
    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        db.flush()
    return notification


def mark_all_read(
    db: Session, *, organization_id: uuid.UUID, user_id: uuid.UUID
) -> int:
    result = db.execute(
        update(Notification)
        .where(
            Notification.organization_id == organization_id,
            Notification.user_id == user_id,
            Notification.read_at.is_(None),
        )
        .values(read_at=datetime.now(UTC))
    )
    db.flush()
    return int(result.rowcount or 0)
