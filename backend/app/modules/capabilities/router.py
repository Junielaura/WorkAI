import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.deps import OrgContext, require_permission
from app.core.errors import AppError, NotFoundError
from app.core.permissions import Permission
from app.db.session import get_db
from app.modules.audit import service as audit_service
from app.modules.capabilities import service
from app.modules.capabilities.analysis import describe, linear_forecast
from app.modules.capabilities.models import Connector
from app.modules.capabilities.schemas import (
    ActivityList,
    ActivityOut,
    ConnectorCreate,
    ConnectorOut,
    ConnectorTestOut,
    ConnectorUpdate,
    KnowledgeCreate,
    KnowledgeList,
    KnowledgeOut,
    KnowledgeUpdate,
    MarketplaceItem,
    PredictionOut,
    PublicSandboxRequest,
    SandboxOut,
    SeriesRequest,
)
from app.services.http_connector import execute_http_connector

public_router = APIRouter()
router = APIRouter()
knowledge_router = APIRouter()
marketplace_router = APIRouter()
connectors_router = APIRouter()
activity_router = APIRouter()


@public_router.post("/sandbox/public", response_model=SandboxOut)
def public_sandbox(
    payload: PublicSandboxRequest, db: Annotated[Session, Depends(get_db)]
) -> SandboxOut:
    del db
    return SandboxOut(**describe(payload.values))


@router.post("/predict", response_model=PredictionOut)
def predict(
    payload: SeriesRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_READ))],
) -> PredictionOut:
    del ctx
    try:
        return PredictionOut(**linear_forecast(payload.values, payload.horizon))
    except ValueError as exc:
        raise AppError(str(exc)) from exc


@router.post("/sandbox", response_model=SandboxOut)
def sandbox(
    payload: PublicSandboxRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_READ))],
) -> SandboxOut:
    del ctx
    return SandboxOut(**describe(payload.values))


@knowledge_router.get("", response_model=KnowledgeList)
def list_articles(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
    q: Annotated[str | None, Query()] = None,
    tag: Annotated[str | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> KnowledgeList:
    items, total = service.list_articles(
        ctx.db,
        organization_id=ctx.organization.id,
        q=q,
        tag=tag,
        status=status_filter,
    )
    return KnowledgeList(
        items=[KnowledgeOut.model_validate(item) for item in items], total=total
    )


@knowledge_router.post("", response_model=KnowledgeOut, status_code=status.HTTP_201_CREATED)
def create_article(
    payload: KnowledgeCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> KnowledgeOut:
    article = service.create_article(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        data=payload.model_dump(),
    )
    audit_service.record(
        ctx.db,
        action="knowledge.create",
        resource_type="knowledge",
        resource_id=str(article.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return KnowledgeOut.model_validate(article)


@knowledge_router.get("/{article_id}", response_model=KnowledgeOut)
def get_article(
    article_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> KnowledgeOut:
    return KnowledgeOut.model_validate(
        service.get_article(
            ctx.db, organization_id=ctx.organization.id, article_id=article_id
        )
    )


@knowledge_router.patch("/{article_id}", response_model=KnowledgeOut)
def update_article(
    article_id: uuid.UUID,
    payload: KnowledgeUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> KnowledgeOut:
    article = service.get_article(
        ctx.db, organization_id=ctx.organization.id, article_id=article_id
    )
    service.update_article(
        ctx.db, article, user_id=ctx.user.id, data=payload.model_dump(exclude_unset=True)
    )
    return KnowledgeOut.model_validate(article)


@knowledge_router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_article(
    article_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> Response:
    article = service.get_article(
        ctx.db, organization_id=ctx.organization.id, article_id=article_id
    )
    ctx.db.delete(article)
    ctx.db.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@marketplace_router.get("", response_model=list[MarketplaceItem])
def list_marketplace(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> list[MarketplaceItem]:
    del ctx
    return [MarketplaceItem(**item) for item in service.MARKETPLACE]


@marketplace_router.post(
    "/{item_id}/install",
    response_model=Any,
    status_code=status.HTTP_201_CREATED,
)
def install_marketplace_item(
    item_id: str,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> Any:
    from app.modules.workflows import service as workflows_service
    from app.modules.workflows.schemas import WorkflowOut

    template = next((item for item in service.MARKETPLACE if item["id"] == item_id), None)
    if template is None:
        raise NotFoundError("Marketplace item not found")
    workflow = workflows_service.create_workflow(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        data={
            "name": template["name"],
            "description": template["description"],
            "trigger_type": "manual",
            "steps": template["steps"],
        },
    )
    audit_service.record(
        ctx.db,
        action="marketplace.install",
        resource_type="workflow",
        resource_id=str(workflow.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"template": item_id},
    )
    return WorkflowOut.model_validate(workflow)


@connectors_router.get("", response_model=list[ConnectorOut])
def list_connectors(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ORG_READ))],
) -> list[ConnectorOut]:
    return [
        ConnectorOut.model_validate(item)
        for item in service.list_connectors(ctx.db, ctx.organization.id)
    ]


@connectors_router.post("", response_model=ConnectorOut, status_code=status.HTTP_201_CREATED)
def create_connector(
    payload: ConnectorCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> ConnectorOut:
    connector = Connector(
        organization_id=ctx.organization.id,
        created_by=ctx.user.id,
        **payload.model_dump(),
    )
    ctx.db.add(connector)
    ctx.db.flush()
    audit_service.record(
        ctx.db,
        action="connector.create",
        resource_type="connector",
        resource_id=str(connector.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"kind": connector.kind},
    )
    return ConnectorOut.model_validate(connector)


@connectors_router.patch("/{connector_id}", response_model=ConnectorOut)
def update_connector(
    connector_id: uuid.UUID,
    payload: ConnectorUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> ConnectorOut:
    connector = service.get_connector(
        ctx.db, organization_id=ctx.organization.id, connector_id=connector_id
    )
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(connector, key, value)
    ctx.db.flush()
    audit_service.record(
        ctx.db,
        action="connector.update",
        resource_type="connector",
        resource_id=str(connector.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return ConnectorOut.model_validate(connector)


@connectors_router.post("/{connector_id}/test", response_model=ConnectorTestOut)
async def test_connector(
    connector_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> ConnectorTestOut:
    connector = service.get_connector(
        ctx.db, organization_id=ctx.organization.id, connector_id=connector_id
    )
    if connector.kind not in {"http", "webhook"}:
        raise AppError("Ce type de connecteur ne réalise pas d'appel HTTP sortant.")
    try:
        result = await execute_http_connector(connector.config or {})
    except AppError as exc:
        audit_service.record(
            ctx.db,
            action="connector.test",
            resource_type="connector",
            resource_id=str(connector.id),
            organization_id=ctx.organization.id,
            actor_id=ctx.user.id,
            result="failure",
            meta={"error": exc.message},
        )
        return ConnectorTestOut(ok=False, error=exc.message)
    audit_service.record(
        ctx.db,
        action="connector.test",
        resource_type="connector",
        resource_id=str(connector.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return ConnectorTestOut(ok=True, result=result)


@connectors_router.delete("/{connector_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_connector(
    connector_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> Response:
    connector = service.get_connector(
        ctx.db, organization_id=ctx.organization.id, connector_id=connector_id
    )
    ctx.db.delete(connector)
    ctx.db.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@activity_router.get("", response_model=ActivityList)
def list_activity(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ORG_READ))],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ActivityList:
    items, total = service.activity(
        ctx.db, organization_id=ctx.organization.id, limit=limit, offset=offset
    )
    return ActivityList(
        items=[ActivityOut.model_validate(item) for item in items], total=total
    )
