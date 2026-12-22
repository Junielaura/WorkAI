import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.modules.organizations.models import Membership
from app.modules.tasks.models import Task, TaskComment

TASK_STATUSES = {"todo", "in_progress", "review", "done", "cancelled"}


def _validate_assignee(
    db: Session, organization_id: uuid.UUID, assignee_id: uuid.UUID | None
) -> None:
    if assignee_id is None:
        return
    membership = db.execute(
        select(Membership).where(
            Membership.organization_id == organization_id,
            Membership.user_id == assignee_id,
        )
    ).scalar_one_or_none()
    if membership is None:
        raise AppError("L'assigné doit être membre de l'organisation.")


def get_task(
    db: Session, *, organization_id: uuid.UUID, task_id: uuid.UUID
) -> Task:
    task = db.get(Task, task_id)
    if task is None or task.organization_id != organization_id:
        raise NotFoundError("Task not found")
    return task


def list_tasks(
    db: Session,
    *,
    organization_id: uuid.UUID,
    status: str | None = None,
    assignee_id: uuid.UUID | None = None,
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[Task], int]:
    filters: list[Any] = [Task.organization_id == organization_id]
    if status:
        filters.append(Task.status == status)
    if assignee_id:
        filters.append(Task.assignee_id == assignee_id)
    if q:
        pattern = f"%{q.strip()}%"
        filters.append(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))
    total = db.execute(select(func.count()).select_from(Task).where(*filters)).scalar_one()
    items = (
        db.execute(
            select(Task)
            .where(*filters)
            .order_by(Task.sort_order, Task.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return list(items), int(total)


def create_task(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    data: dict[str, Any],
) -> Task:
    _validate_assignee(db, organization_id, data.get("assignee_id"))
    task = Task(organization_id=organization_id, created_by=user_id, **data)
    if task.status == "done":
        task.completed_at = datetime.now(UTC)
    db.add(task)
    db.flush()
    return task


def update_task(db: Session, task: Task, data: dict[str, Any]) -> Task:
    if "assignee_id" in data:
        _validate_assignee(db, task.organization_id, data["assignee_id"])
    for key, value in data.items():
        setattr(task, key, value)
    if task.status == "done":
        task.completed_at = task.completed_at or datetime.now(UTC)
    else:
        task.completed_at = None
    db.flush()
    return task


def delete_task(db: Session, task: Task) -> None:
    db.delete(task)
    db.flush()


def add_comment(
    db: Session, *, task: Task, author_id: uuid.UUID, body: str
) -> TaskComment:
    comment = TaskComment(task_id=task.id, author_id=author_id, body=body)
    db.add(comment)
    db.flush()
    return comment


def list_comments(db: Session, task_id: uuid.UUID) -> list[TaskComment]:
    return list(
        db.execute(
            select(TaskComment)
            .where(TaskComment.task_id == task_id)
            .order_by(TaskComment.created_at)
        )
        .scalars()
        .all()
    )
