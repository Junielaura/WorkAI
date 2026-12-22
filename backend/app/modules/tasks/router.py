import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission
from app.modules.audit import service as audit_service
from app.modules.tasks import service
from app.modules.tasks.schemas import (
    TaskCommentCreate,
    TaskCommentOut,
    TaskCreate,
    TaskListResponse,
    TaskOut,
    TaskUpdate,
)

router = APIRouter()


@router.get("", response_model=TaskListResponse)
def list_tasks(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.TASK_READ))],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    assignee_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskListResponse:
    items, total = service.list_tasks(
        ctx.db,
        organization_id=ctx.organization.id,
        status=status_filter,
        assignee_id=assignee_id,
        q=q,
        limit=limit,
        offset=offset,
    )
    return TaskListResponse(
        items=[TaskOut.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.TASK_WRITE))],
) -> TaskOut:
    task = service.create_task(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        data=payload.model_dump(),
    )
    audit_service.record(
        ctx.db,
        action="task.create",
        resource_type="task",
        resource_id=str(task.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return TaskOut.model_validate(task)


@router.get("/{task_id}", response_model=TaskOut)
def get_task(
    task_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.TASK_READ))],
) -> TaskOut:
    return TaskOut.model_validate(
        service.get_task(ctx.db, organization_id=ctx.organization.id, task_id=task_id)
    )


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.TASK_WRITE))],
) -> TaskOut:
    task = service.get_task(
        ctx.db, organization_id=ctx.organization.id, task_id=task_id
    )
    service.update_task(ctx.db, task, payload.model_dump(exclude_unset=True))
    audit_service.record(
        ctx.db,
        action="task.update",
        resource_type="task",
        resource_id=str(task.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return TaskOut.model_validate(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.TASK_WRITE))],
) -> Response:
    task = service.get_task(
        ctx.db, organization_id=ctx.organization.id, task_id=task_id
    )
    service.delete_task(ctx.db, task)
    audit_service.record(
        ctx.db,
        action="task.delete",
        resource_type="task",
        resource_id=str(task_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{task_id}/comments", response_model=list[TaskCommentOut])
def list_comments(
    task_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.TASK_READ))],
) -> list[TaskCommentOut]:
    service.get_task(ctx.db, organization_id=ctx.organization.id, task_id=task_id)
    return [
        TaskCommentOut.model_validate(comment)
        for comment in service.list_comments(ctx.db, task_id)
    ]


@router.post(
    "/{task_id}/comments",
    response_model=TaskCommentOut,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    task_id: uuid.UUID,
    payload: TaskCommentCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.TASK_WRITE))],
) -> TaskCommentOut:
    task = service.get_task(
        ctx.db, organization_id=ctx.organization.id, task_id=task_id
    )
    comment = service.add_comment(
        ctx.db, task=task, author_id=ctx.user.id, body=payload.body
    )
    audit_service.record(
        ctx.db,
        action="task.comment.create",
        resource_type="task",
        resource_id=str(task_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return TaskCommentOut.model_validate(comment)
