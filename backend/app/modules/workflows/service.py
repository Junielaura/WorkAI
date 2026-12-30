import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.modules.notifications import service as notifications_service
from app.modules.tasks import service as tasks_service
from app.modules.workflows.models import WorkflowDefinition, WorkflowRun

STEP_TYPES = {"create_task", "notification", "noop"}
PRIORITIES = {"low", "medium", "high", "urgent"}


def get_workflow(
    db: Session, *, organization_id: uuid.UUID, workflow_id: uuid.UUID
) -> WorkflowDefinition:
    workflow = db.get(WorkflowDefinition, workflow_id)
    if workflow is None or workflow.organization_id != organization_id:
        raise NotFoundError("Workflow not found")
    return workflow


def list_workflows(
    db: Session, *, organization_id: uuid.UUID
) -> list[WorkflowDefinition]:
    return list(
        db.execute(
            select(WorkflowDefinition)
            .where(WorkflowDefinition.organization_id == organization_id)
            .order_by(WorkflowDefinition.created_at.desc())
        )
        .scalars()
        .all()
    )


def validate_steps(steps: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    for index, step in enumerate(steps, start=1):
        step_type = step.get("type")
        config = step.get("config") or {}
        if step_type not in STEP_TYPES:
            errors.append(f"Étape {index} : type inconnu ({step_type}).")
            continue
        if not isinstance(config, dict):
            errors.append(f"Étape {index} : configuration invalide.")
            continue
        if step_type == "create_task":
            if not str(config.get("title", "")).strip():
                errors.append(f"Étape {index} : le titre de la tâche est requis.")
            priority = config.get("priority", "medium")
            if priority not in PRIORITIES:
                errors.append(f"Étape {index} : priorité inconnue ({priority}).")
        if step_type == "notification":
            if not str(config.get("title", "")).strip():
                errors.append(f"Étape {index} : le titre de la notification est requis.")
            if not str(config.get("body", "")).strip():
                errors.append(f"Étape {index} : le corps de la notification est requis.")
    return errors


def create_workflow(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    data: dict[str, Any],
) -> WorkflowDefinition:
    steps = data.get("steps", [])
    errors = validate_steps(steps)
    if errors:
        raise AppError("; ".join(errors))
    workflow = WorkflowDefinition(
        organization_id=organization_id,
        created_by=user_id,
        status="draft",
        version=1,
        **data,
    )
    db.add(workflow)
    db.flush()
    return workflow


def update_workflow(
    db: Session, workflow: WorkflowDefinition, data: dict[str, Any]
) -> WorkflowDefinition:
    if workflow.status != "draft":
        raise AppError("Seul un workflow en brouillon peut être modifié.")
    if "steps" in data:
        errors = validate_steps(data["steps"])
        if errors:
            raise AppError("; ".join(errors))
    for key, value in data.items():
        setattr(workflow, key, value)
    db.flush()
    return workflow


def delete_workflow(db: Session, workflow: WorkflowDefinition) -> None:
    db.delete(workflow)
    db.flush()


def validate_workflow(workflow: WorkflowDefinition) -> tuple[bool, list[str]]:
    errors = validate_steps(workflow.steps or [])
    return not errors, errors


def publish_workflow(workflow: WorkflowDefinition) -> WorkflowDefinition:
    valid, errors = validate_workflow(workflow)
    if not valid:
        raise AppError("; ".join(errors))
    workflow.status = "published"
    workflow.published_at = datetime.now(UTC)
    return workflow


def simulate_workflow(workflow: WorkflowDefinition) -> list[dict[str, Any]]:
    actions = []
    for step in workflow.steps or []:
        config = step.get("config") or {}
        if step["type"] == "create_task":
            actions.append(
                {
                    "type": "create_task",
                    "summary": f"Créer la tâche « {config.get('title')} »",
                    "priority": config.get("priority", "medium"),
                }
            )
        elif step["type"] == "notification":
            actions.append(
                {
                    "type": "notification",
                    "summary": f"Notifier « {config.get('title')} »",
                }
            )
        else:
            actions.append({"type": "noop", "summary": "Aucune action"})
    return actions


def list_runs(
    db: Session, *, workflow_id: uuid.UUID
) -> list[WorkflowRun]:
    return list(
        db.execute(
            select(WorkflowRun)
            .where(WorkflowRun.workflow_id == workflow_id)
            .order_by(WorkflowRun.created_at.desc())
        )
        .scalars()
        .all()
    )


def run_workflow(
    db: Session,
    *,
    workflow: WorkflowDefinition,
    user_id: uuid.UUID,
    idempotency_key: str | None,
    input_payload: dict[str, Any],
    trigger: str = "manual",
) -> WorkflowRun:
    if workflow.status != "published":
        raise AppError("Le workflow doit être publié avant exécution.")
    if idempotency_key:
        existing = db.execute(
            select(WorkflowRun).where(
                WorkflowRun.workflow_id == workflow.id,
                WorkflowRun.idempotency_key == idempotency_key,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    from app.modules.billing import quotas

    quotas.check_quota(db, workflow.organization_id, "workflow_runs", 1)
    run = WorkflowRun(
        workflow_id=workflow.id,
        organization_id=workflow.organization_id,
        status="running",
        trigger=trigger,
        input_payload=input_payload,
        idempotency_key=idempotency_key,
        started_at=datetime.now(UTC),
        created_by=user_id,
    )
    db.add(run)
    db.flush()

    executed: list[dict[str, Any]] = []
    try:
        for step in workflow.steps or []:
            config = step.get("config") or {}
            if step["type"] == "create_task":
                task = tasks_service.create_task(
                    db,
                    organization_id=workflow.organization_id,
                    user_id=user_id,
                    data={
                        "title": str(config.get("title", "Tâche du workflow"))[:255],
                        "description": config.get("description"),
                        "priority": config.get("priority", "medium"),
                        "status": "todo",
                        "assignee_id": config.get("assignee_id"),
                        "due_date": None,
                    },
                )
                executed.append({"type": "create_task", "task_id": str(task.id)})
            elif step["type"] == "notification":
                notification = notifications_service.create(
                    db,
                    organization_id=workflow.organization_id,
                    user_id=user_id,
                    kind="workflow",
                    title=str(config.get("title", "Workflow exécuté")),
                    body=str(config.get("body", "")),
                    resource_type="workflow",
                    resource_id=str(workflow.id),
                )
                executed.append(
                    {"type": "notification", "notification_id": str(notification.id)}
                )
            else:
                executed.append({"type": "noop"})
        run.status = "succeeded"
        run.output_payload = {"actions": executed}
        run.finished_at = datetime.now(UTC)
    except Exception as exc:  # noqa: BLE001 - recorded on the run
        run.status = "failed"
        run.error_message = str(exc)[:2000]
        run.finished_at = datetime.now(UTC)
        run.output_payload = {"actions": executed}
    db.flush()
    return run


def run_scheduled_workflows(db: Session, *, now: datetime | None = None) -> int:
    """Run every published workflow whose ``trigger_type`` is ``"schedule"``.

    Beat calls this hourly. An idempotency key scoped to the hour guarantees at most one
    run per workflow per hour even if the task is delivered more than once.
    """
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    bucket = current.strftime("%Y%m%d%H")
    workflows = list(
        db.execute(
            select(WorkflowDefinition).where(
                WorkflowDefinition.status == "published",
                WorkflowDefinition.trigger_type == "schedule",
            )
        )
        .scalars()
        .all()
    )
    count = 0
    for workflow in workflows:
        try:
            run_workflow(
                db,
                workflow=workflow,
                user_id=workflow.created_by,
                idempotency_key=f"schedule:{workflow.id}:{bucket}",
                input_payload={"scheduled": True, "bucket": bucket},
                trigger="schedule",
            )
        except AppError:
            continue
        count += 1
    return count
