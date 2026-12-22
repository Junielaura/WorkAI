import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import JSONResponse

from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission
from app.modules.audit import service as audit_service
from app.modules.dashboards import service
from app.modules.dashboards.schemas import (
    DashboardCreate,
    DashboardDetail,
    DashboardSummary,
    DatasetCreate,
    DatasetOut,
    KpiCreate,
    KpiOut,
    KpiUpdate,
)

router = APIRouter()


@router.post("", response_model=DashboardDetail, status_code=status.HTTP_201_CREATED)
def create_dashboard(
    payload: DashboardCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> DashboardDetail:
    dashboard = service.create_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        title=payload.title,
        description=payload.description,
    )
    audit_service.record(
        ctx.db,
        action="dashboard.create",
        resource_type="dashboard",
        resource_id=str(dashboard.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return service.dashboard_detail(dashboard)


@router.get("", response_model=list[DashboardSummary])
def list_dashboards(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_READ))],
) -> list[DashboardSummary]:
    dashboards = service.list_dashboards(
        ctx.db, organization_id=ctx.organization.id
    )
    return [service.dashboard_summary(item) for item in dashboards]


@router.get("/{dashboard_id}", response_model=DashboardDetail)
def get_dashboard(
    dashboard_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_READ))],
) -> DashboardDetail:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    return service.dashboard_detail(dashboard)


@router.get("/{dashboard_id}/export")
def export_dashboard(
    dashboard_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_READ))],
    fmt: Annotated[Literal["json", "csv"], Query(alias="format")] = "json",
) -> Response:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    if fmt == "csv":
        return Response(
            content=service.dashboard_export_csv(dashboard),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="dashboard-kpi.csv"'
            },
        )
    return JSONResponse(content=service.dashboard_export(dashboard))


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dashboard(
    dashboard_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> None:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    audit_service.record(
        ctx.db,
        action="dashboard.delete",
        resource_type="dashboard",
        resource_id=str(dashboard.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    service.delete_dashboard(ctx.db, dashboard)


@router.post(
    "/{dashboard_id}/datasets",
    response_model=DatasetOut,
    status_code=status.HTTP_201_CREATED,
)
def create_dataset(
    dashboard_id: uuid.UUID,
    payload: DatasetCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> DatasetOut:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    dataset = service.create_dataset(
        ctx.db,
        dashboard=dashboard,
        document_id=payload.document_id,
        sheet_name=payload.sheet_name,
    )
    audit_service.record(
        ctx.db,
        action="dashboard.dataset.create",
        resource_type="dashboard_dataset",
        resource_id=str(dataset.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"document_id": str(dataset.document_id), "rows": dataset.row_count},
    )
    return service.dataset_out(dataset)


@router.get("/{dashboard_id}/datasets/{dataset_id}/export")
def export_dataset(
    dashboard_id: uuid.UUID,
    dataset_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_READ))],
) -> Response:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    dataset = service.get_dataset(dashboard, dataset_id)
    return Response(
        content=service.dataset_csv(ctx.db, dataset),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{service.dataset_csv_name(dataset)}"'
            )
        },
    )


@router.delete(
    "/{dashboard_id}/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_dataset(
    dashboard_id: uuid.UUID,
    dataset_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> None:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    dataset = service.get_dataset(dashboard, dataset_id)
    audit_service.record(
        ctx.db,
        action="dashboard.dataset.delete",
        resource_type="dashboard_dataset",
        resource_id=str(dataset.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    service.delete_dataset(ctx.db, dashboard, dataset)


@router.post(
    "/{dashboard_id}/kpis",
    response_model=KpiOut,
    status_code=status.HTTP_201_CREATED,
)
def create_kpi(
    dashboard_id: uuid.UUID,
    payload: KpiCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> KpiOut:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    kpi = service.create_kpi(
        ctx.db,
        dashboard=dashboard,
        user_id=ctx.user.id,
        dataset_id=payload.dataset_id,
        name=payload.name,
        definition=payload.definition,
        unit=payload.unit,
        period_label=payload.period_label,
        spec=payload.spec,
    )
    audit_service.record(
        ctx.db,
        action="dashboard.kpi.create",
        resource_type="dashboard_kpi",
        resource_id=str(kpi.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"formula": kpi.formula},
    )
    return service.kpi_out(kpi)


@router.patch("/{dashboard_id}/kpis/{kpi_id}", response_model=KpiOut)
def update_kpi(
    dashboard_id: uuid.UUID,
    kpi_id: uuid.UUID,
    payload: KpiUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> KpiOut:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    kpi = service.get_kpi(dashboard, kpi_id)
    service.update_kpi(
        ctx.db,
        kpi=kpi,
        dataset=kpi.dataset,
        name=payload.name,
        definition=payload.definition,
        unit=payload.unit,
        period_label=payload.period_label,
        spec=payload.spec,
    )
    audit_service.record(
        ctx.db,
        action="dashboard.kpi.update",
        resource_type="dashboard_kpi",
        resource_id=str(kpi.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return service.kpi_out(kpi)


@router.post("/{dashboard_id}/kpis/{kpi_id}/compute", response_model=KpiOut)
def compute_kpi(
    dashboard_id: uuid.UUID,
    kpi_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> KpiOut:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    kpi = service.get_kpi(dashboard, kpi_id)
    service.compute_kpi(ctx.db, kpi, kpi.dataset)
    return service.kpi_out(kpi)


@router.delete(
    "/{dashboard_id}/kpis/{kpi_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_kpi(
    dashboard_id: uuid.UUID,
    kpi_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DASHBOARD_WRITE))],
) -> None:
    dashboard = service.get_dashboard(
        ctx.db,
        organization_id=ctx.organization.id,
        dashboard_id=dashboard_id,
    )
    kpi = service.get_kpi(dashboard, kpi_id)
    audit_service.record(
        ctx.db,
        action="dashboard.kpi.delete",
        resource_type="dashboard_kpi",
        resource_id=str(kpi.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    service.delete_kpi(ctx.db, dashboard, kpi)
