import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import OrgContext, require_permission
from app.core.errors import AppError, NotFoundError
from app.core.permissions import Permission
from app.db.session import get_db
from app.modules.audit import service as audit_service
from app.modules.capabilities import service
from app.modules.capabilities.analysis import describe, linear_forecast
from app.modules.capabilities.models import Connector, PredictAnalysis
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
    PredictionList,
    PublicSandboxRequest,
    SandboxOut,
    SeriesRequest,
)


def _mask_connector_config(config: Any) -> dict[str, Any]:
    """Mask sensitive fields in connector config for UI display."""
    if not isinstance(config, dict):
        return {}
    sensitive_prefixes = ("api_key", "auth_token", "password", "secret", "token")
    masked: dict[str, Any] = {}
    for key, value in config.items():
        key_lower = key.lower()
        if key_lower in sensitive_prefixes and isinstance(value, str):
            masked[key] = "••••••••"
        else:
            masked[key] = value
    return masked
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
    try:
        result = linear_forecast(payload.values, payload.horizon)
        analysis = PredictAnalysis(
            organization_id=ctx.organization.id,
            created_by=ctx.user.id,
            values=payload.values,
            forecast=result["forecast"],
            anomaly_indices=result["anomaly_indices"],
            horizon=payload.horizon,
            slope=result["slope"],
            intercept=result["intercept"],
            r2=result["r2"],
            trend=result["trend"],
        )
        ctx.db.add(analysis)
        ctx.db.flush()
        ctx.db.refresh(analysis)
        audit_service.record(
            ctx.db,
            action="forecast.create",
            resource_type="predict_analysis",
            resource_id=str(analysis.id),
            organization_id=ctx.organization.id,
            actor_id=ctx.user.id,
            meta={"horizon": payload.horizon, "input_count": len(payload.values)},
        )
        return PredictionOut(
            **result,
            id=analysis.id,
            values=payload.values,
            horizon=payload.horizon,
            created_at=analysis.created_at,
        )
    except ValueError as exc:
        raise AppError(str(exc)) from exc


@router.get("/predict/history", response_model=PredictionList)
def prediction_history(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_READ))],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PredictionList:
    base = select(PredictAnalysis).where(
        PredictAnalysis.organization_id == ctx.organization.id
    )
    total = int(ctx.db.execute(select(func.count()).select_from(base.subquery())).scalar_one())
    rows = ctx.db.execute(
        base.order_by(PredictAnalysis.created_at.desc()).limit(limit).offset(offset)
    ).scalars().all()
    items = [
        PredictionOut(
            id=row.id,
            values=row.values,
            horizon=row.horizon,
            forecast=row.forecast,
            slope=row.slope,
            intercept=row.intercept,
            r2=row.r2,
            trend=row.trend,
            anomaly_indices=row.anomaly_indices,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return PredictionList(items=items, total=total)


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
    from app.modules.marketplace import service as marketplace_service

    listings = marketplace_service.list_published_listings(ctx.db)
    return [
        MarketplaceItem(
            id=str(item.id),
            name=item.name,
            description=item.description,
            category=item.category,
            steps=item.steps,
        )
        for item in listings
    ]


@marketplace_router.post(
    "/{item_id}/install",
    response_model=Any,
    status_code=status.HTTP_201_CREATED,
)
def install_marketplace_item(
    item_id: str,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> Any:
    import uuid

    from app.modules.marketplace import service as marketplace_service
    from app.modules.workflows.schemas import WorkflowOut

    try:
        listing_id = uuid.UUID(item_id)
    except ValueError as exc:
        raise NotFoundError("Marketplace item not found") from exc
    workflow = marketplace_service.install_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        listing_id=listing_id,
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
    connectors = service.list_connectors(ctx.db, ctx.organization.id)
    result = []
    for connector in connectors:
        config_masked = _mask_connector_config(connector.config)
        result.append(
            ConnectorOut(
                id=connector.id,
                name=connector.name,
                kind=connector.kind,
                config=config_masked,
                status=connector.status,
                created_by=connector.created_by,
                created_at=connector.created_at,
                updated_at=connector.updated_at,
            )
        )
    return result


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
    config_masked = _mask_connector_config(connector.config)
    return ConnectorOut(
        id=connector.id,
        name=connector.name,
        kind=connector.kind,
        config=config_masked,
        status=connector.status,
        created_by=connector.created_by,
        created_at=connector.created_at,
        updated_at=connector.updated_at,
    )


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
    config_masked = _mask_connector_config(connector.config)
    return ConnectorOut(
        id=connector.id,
        name=connector.name,
        kind=connector.kind,
        config=config_masked,
        status=connector.status,
        created_by=connector.created_by,
        created_at=connector.created_at,
        updated_at=connector.updated_at,
    )


@connectors_router.post("/{connector_id}/test", response_model=ConnectorTestOut)
async def test_connector(
    connector_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> ConnectorTestOut:
    connector = service.get_connector(
        ctx.db, organization_id=ctx.organization.id, connector_id=connector_id
    )
    if connector.status != "active":
        raise AppError("Activez le connecteur avant de le tester.")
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
