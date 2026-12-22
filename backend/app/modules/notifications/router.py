import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.deps import OrgContext, get_org_context
from app.modules.notifications import service
from app.modules.notifications.schemas import NotificationOut

router = APIRouter()


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    ctx: Annotated[OrgContext, Depends(get_org_context)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[NotificationOut]:
    items = service.list_notifications(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        unread_only=unread_only,
        limit=limit,
    )
    return [NotificationOut.model_validate(item) for item in items]


@router.post("/read-all")
def read_all_notifications(
    ctx: Annotated[OrgContext, Depends(get_org_context)],
) -> dict[str, int]:
    updated = service.mark_all_read(
        ctx.db, organization_id=ctx.organization.id, user_id=ctx.user.id
    )
    return {"updated": updated}


@router.post("/{notification_id}/read", response_model=NotificationOut)
def read_notification(
    notification_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(get_org_context)],
) -> NotificationOut:
    notification = service.get_notification(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        notification_id=notification_id,
    )
    service.mark_read(ctx.db, notification)
    return NotificationOut.model_validate(notification)
