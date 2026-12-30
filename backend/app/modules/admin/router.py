import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse

from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission
from app.modules.admin import service
from app.modules.admin.schemas import (
    AdminInvoiceList,
    AdminInvoiceOut,
    AdminPlanCreate,
    AdminPlanOut,
    AdminPlanUpdate,
    AdminSubscriptionOut,
    AuditLogList,
    PlanAssignRequest,
)

router = APIRouter()


@router.get("/plans", response_model=list[AdminPlanOut])
def list_plans(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
) -> list[AdminPlanOut]:
    return service.list_plans(ctx.db)


@router.post("/plans", response_model=AdminPlanOut, status_code=201)
def create_plan(
    payload: AdminPlanCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
) -> AdminPlanOut:
    return service.create_plan(
        ctx.db,
        payload=payload,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )


@router.patch("/plans/{plan_id}", response_model=AdminPlanOut)
def update_plan(
    plan_id: uuid.UUID,
    payload: AdminPlanUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
) -> AdminPlanOut:
    return service.update_plan(
        ctx.db,
        plan_id=plan_id,
        payload=payload,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )


@router.get("/subscription", response_model=AdminSubscriptionOut)
def current_subscription(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
) -> AdminSubscriptionOut:
    subscription = service.get_current_subscription(ctx.db, ctx.organization.id)
    return AdminSubscriptionOut.model_validate(
        service.billing_service.subscription_out(subscription)
    )


@router.put("/subscription", response_model=AdminSubscriptionOut)
def assign_subscription(
    payload: PlanAssignRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
) -> AdminSubscriptionOut:
    subscription = service.assign_subscription_plan(
        ctx.db,
        organization_id=ctx.organization.id,
        plan_code=payload.plan_code,
        actor_id=ctx.user.id,
    )
    return AdminSubscriptionOut.model_validate(
        service.billing_service.subscription_out(subscription)
    )


@router.get("/audit-logs/export")
def export_audit_logs(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
    fmt: Annotated[Literal["csv", "json"], Query(alias="format")] = "csv",
    action: Annotated[str | None, Query()] = None,
    resource_type: Annotated[str | None, Query()] = None,
    result: Annotated[str | None, Query()] = None,
    actor_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> Response:
    items = service.list_audit_logs_for_export(
        ctx.db,
        organization_id=ctx.organization.id,
        action=action,
        resource_type=resource_type,
        result=result,
        actor_id=actor_id,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    if fmt == "json":
        return JSONResponse(
            content=[item.model_dump(mode="json") for item in items]
        )
    return Response(
        content=service.audit_logs_csv(items),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="audit-logs.csv"'},
    )


@router.get("/audit-logs", response_model=AuditLogList)
def list_audit_logs(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    action: Annotated[str | None, Query()] = None,
    resource_type: Annotated[str | None, Query()] = None,
    result: Annotated[str | None, Query()] = None,
    actor_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> AuditLogList:
    items, total = service.list_audit_logs(
        ctx.db,
        organization_id=ctx.organization.id,
        limit=limit,
        offset=offset,
        action=action,
        resource_type=resource_type,
        result=result,
        actor_id=actor_id,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    return AuditLogList(items=items, total=total)


@router.get("/invoices/export")
def export_invoices(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
    fmt: Annotated[Literal["csv", "json"], Query(alias="format")] = "csv",
    status: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> Response:
    items = service.list_invoices_for_export(
        ctx.db,
        organization_id=ctx.organization.id,
        status=status,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    if fmt == "json":
        return JSONResponse(
            content=[item.model_dump(mode="json") for item in items]
        )
    return Response(
        content=service.invoices_csv(items),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="invoices.csv"'},
    )


@router.get("/invoices", response_model=AdminInvoiceList)
def list_invoices(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> AdminInvoiceList:
    items, total = service.list_invoices(
        ctx.db,
        organization_id=ctx.organization.id,
        limit=limit,
        offset=offset,
        status=status,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    return AdminInvoiceList(items=items, total=total)


@router.get("/invoices/{invoice_id}/export")
def export_invoice(
    invoice_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
    fmt: Annotated[Literal["csv", "json"], Query(alias="format")] = "csv",
) -> Response:
    item = service.get_invoice(
        ctx.db, organization_id=ctx.organization.id, invoice_id=invoice_id
    )
    if fmt == "json":
        return JSONResponse(content=item.model_dump(mode="json"))
    return Response(
        content=service.invoices_csv([item]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="invoice-{item.number}.csv"'
        },
    )


@router.get("/invoices/{invoice_id}", response_model=AdminInvoiceOut)
def get_invoice(
    invoice_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ADMIN_ACCESS))],
) -> AdminInvoiceOut:
    return service.get_invoice(
        ctx.db, organization_id=ctx.organization.id, invoice_id=invoice_id
    )
