import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog


def record(
    db: Session,
    *,
    action: str,
    resource_type: str,
    result: str = "success",
    organization_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    resource_id: str | None = None,
    meta: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        action=action,
        resource_type=resource_type,
        result=result,
        organization_id=organization_id,
        actor_id=actor_id,
        resource_id=resource_id,
        meta=meta or {},
    )
    db.add(entry)
    return entry
