import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission
from app.modules.audit import service as audit_service
from app.modules.workflows import service
from app.modules.workflows.schemas import (
    SimulationOut,
    ValidationOut,
    WorkflowCreate,
    WorkflowOut,
    WorkflowRunCreate,
    WorkflowRunOut,
    WorkflowUpdate,
)

router = APIRouter()


@router.get("", response_model=list[WorkflowOut])
def list_workflows(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> list[WorkflowOut]:
    return [
        WorkflowOut.model_validate(item)
        for item in service.list_workflows(ctx.db, organization_id=ctx.organization.id)
    ]


@router.post("", response_model=WorkflowOut, status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> WorkflowOut:
    workflow = service.create_workflow(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        data=payload.model_dump(),
    )
    audit_service.record(
        ctx.db,
        action="workflow.create",
        resource_type="workflow",
        resource_id=str(workflow.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return WorkflowOut.model_validate(workflow)


@router.get("/{workflow_id}", response_model=WorkflowOut)
def get_workflow(
    workflow_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> WorkflowOut:
    return WorkflowOut.model_validate(
        service.get_workflow(
            ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
        )
    )


@router.patch("/{workflow_id}", response_model=WorkflowOut)
def update_workflow(
    workflow_id: uuid.UUID,
    payload: WorkflowUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> WorkflowOut:
    workflow = service.get_workflow(
        ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
    )
    service.update_workflow(ctx.db, workflow, payload.model_dump(exclude_unset=True))
    return WorkflowOut.model_validate(workflow)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(
    workflow_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> Response:
    workflow = service.get_workflow(
        ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
    )
    service.delete_workflow(ctx.db, workflow)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{workflow_id}/validate", response_model=ValidationOut)
def validate_workflow(
    workflow_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> ValidationOut:
    workflow = service.get_workflow(
        ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
    )
    valid, errors = service.validate_workflow(workflow)
    return ValidationOut(valid=valid, errors=errors)


@router.post("/{workflow_id}/simulate", response_model=SimulationOut)
def simulate_workflow(
    workflow_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> SimulationOut:
    workflow = service.get_workflow(
        ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
    )
    return SimulationOut(actions=service.simulate_workflow(workflow))


@router.post("/{workflow_id}/publish", response_model=WorkflowOut)
def publish_workflow(
    workflow_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> WorkflowOut:
    workflow = service.get_workflow(
        ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
    )
    service.publish_workflow(workflow)
    ctx.db.flush()
    audit_service.record(
        ctx.db,
        action="workflow.publish",
        resource_type="workflow",
        resource_id=str(workflow.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return WorkflowOut.model_validate(workflow)


@router.post("/{workflow_id}/run", response_model=WorkflowRunOut)
def run_workflow(
    workflow_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_RUN))],
    payload: WorkflowRunCreate | None = None,
) -> WorkflowRunOut:
    workflow = service.get_workflow(
        ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
    )
    body = payload or WorkflowRunCreate()
    run = service.run_workflow(
        ctx.db,
        workflow=workflow,
        user_id=ctx.user.id,
        idempotency_key=body.idempotency_key,
        input_payload=body.input,
    )
    audit_service.record(
        ctx.db,
        action="workflow.run",
        resource_type="workflow",
        resource_id=str(workflow.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"run_id": str(run.id), "status": run.status},
    )
    return WorkflowRunOut.model_validate(run)


@router.get("/{workflow_id}/runs", response_model=list[WorkflowRunOut])
def list_runs(
    workflow_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> list[WorkflowRunOut]:
    service.get_workflow(
        ctx.db, organization_id=ctx.organization.id, workflow_id=workflow_id
    )
    return [
        WorkflowRunOut.model_validate(run)
        for run in service.list_runs(ctx.db, workflow_id=workflow_id)
    ]
