import json
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.deps import OrgContext, require_permission
from app.core.errors import NotFoundError
from app.core.permissions import Permission
from app.modules.audit import service as audit_service
from app.modules.deliverables.renderers import FORMAT_MIME
from app.modules.reports import service
from app.modules.reports.models import Report, ReportRun
from app.modules.reports.schemas import (
    LifecycleAction,
    ReportCreate,
    ReportDetail,
    ReportRunOut,
    ReportRunRequest,
    ReportRunSummary,
    ReportSummary,
    ReportUpdate,
)

router = APIRouter()


@router.get("/public", response_model=list[ReportSummary], tags=["public"])
def public_list_reports(
    q: str | None = None,
) -> list[ReportSummary]:
    """Lister les rapports accessibles publiquement (sans authentification requise).
    Cette endpoint est destiné à affichage sur l'expérience publique.
    """
    return []


def _report_create_context(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_WRITE))],
) -> OrgContext:
    from app.modules.billing import quotas

    quotas.check_quota(ctx.db, ctx.organization.id, "reports", 1)
    return ctx


@router.post("", response_model=ReportDetail, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreate,
    ctx: Annotated[OrgContext, Depends(_report_create_context)],
) -> ReportDetail:
    report = service.create_report(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        title=payload.title,
        description=payload.description,
        frequency=payload.frequency,
        timezone=payload.timezone,
        document_ids=payload.document_ids,
        dashboard_id=payload.dashboard_id,
        compare_previous=payload.compare_previous,
        schedule_enabled=payload.schedule_enabled,
    )
    audit_service.record(
        ctx.db,
        action="report.create",
        resource_type="report",
        resource_id=str(report.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"frequency": report.frequency, "timezone": report.timezone},
    )
    return service.report_detail(report)


@router.get("", response_model=list[ReportSummary])
def list_reports(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_READ))],
) -> list[ReportSummary]:
    reports = service.list_reports(ctx.db, organization_id=ctx.organization.id)
    return [service.report_summary(report) for report in reports]


@router.get("/{report_id}", response_model=ReportDetail)
def get_report(
    report_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_READ))],
) -> ReportDetail:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    return service.report_detail(report)


@router.patch("/{report_id}", response_model=ReportDetail)
def update_report(
    report_id: uuid.UUID,
    payload: ReportUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_WRITE))],
) -> ReportDetail:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    service.update_report(ctx.db, report, payload)
    audit_service.record(
        ctx.db,
        action="report.update",
        resource_type="report",
        resource_id=str(report.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return service.report_detail(report)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_WRITE))],
) -> None:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    audit_service.record(
        ctx.db,
        action="report.delete",
        resource_type="report",
        resource_id=str(report.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    service.delete_report(ctx.db, report)


@router.post("/{report_id}/run", response_model=ReportRunOut)
def run_report(
    report_id: uuid.UUID,
    payload: ReportRunRequest,
    response: Response,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_WRITE))],
) -> ReportRunOut:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run, created = service.trigger_run(
        ctx.db,
        report,
        period_start=payload.period_start,
        period_end=payload.period_end,
    )
    response.status_code = (
        status.HTTP_201_CREATED if created else status.HTTP_200_OK
    )
    audit_service.record(
        ctx.db,
        action="report.run",
        resource_type="report_run",
        resource_id=str(run.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={
            "report_id": str(report.id),
            "status": run.status,
            "period_start": run.period_start.isoformat(),
            "period_end": run.period_end.isoformat(),
        },
    )
    return service.run_out(run)


@router.get("/{report_id}/runs", response_model=list[ReportRunSummary])
def list_report_runs(
    report_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_READ))],
) -> list[ReportRunSummary]:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    return [
        service.run_summary(run)
        for run in service.sorted_runs(report)
    ]


@router.get("/{report_id}/runs/{run_id}", response_model=ReportRunOut)
def get_report_run(
    report_id: uuid.UUID,
    run_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_READ))],
) -> ReportRunOut:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run = service.get_run(report, run_id)
    return service.run_out(run)


@router.post("/{report_id}/runs/{run_id}/approve", response_model=ReportRunOut)
def approve_report_run(
    report_id: uuid.UUID,
    run_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
    payload: LifecycleAction | None = None,
) -> ReportRunOut:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run = service.get_run(report, run_id)
    service.approve_run(
        ctx.db,
        report,
        run,
        user_id=ctx.user.id,
        comment=payload.comment if payload else None,
    )
    audit_service.record(
        ctx.db,
        action="report.approve",
        resource_type="report_run",
        resource_id=str(run.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return service.run_out(run)


@router.post("/{report_id}/runs/{run_id}/reject", response_model=ReportRunOut)
def reject_report_run(
    report_id: uuid.UUID,
    run_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
    payload: LifecycleAction | None = None,
) -> ReportRunOut:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run = service.get_run(report, run_id)
    service.reject_run(
        ctx.db,
        report,
        run,
        user_id=ctx.user.id,
        comment=payload.comment if payload else None,
    )
    audit_service.record(
        ctx.db,
        action="report.reject",
        resource_type="report_run",
        resource_id=str(run.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return service.run_out(run)


@router.post("/{report_id}/runs/{run_id}/publish", response_model=ReportRunOut)
def publish_report_run(
    report_id: uuid.UUID,
    run_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
) -> ReportRunOut:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run = service.get_run(report, run_id)
    service.publish_run(ctx.db, report, run, user_id=ctx.user.id)
    audit_service.record(
        ctx.db,
        action="report.publish",
        resource_type="report_run",
        resource_id=str(run.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return service.run_out(run)


@router.post("/{report_id}/runs/{run_id}/archive", response_model=ReportRunOut)
def archive_report_run(
    report_id: uuid.UUID,
    run_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
) -> ReportRunOut:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run = service.get_run(report, run_id)
    service.archive_run(ctx.db, report, run)
    audit_service.record(
        ctx.db,
        action="report.archive",
        resource_type="report_run",
        resource_id=str(run.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return service.run_out(run)


@router.get("/{report_id}/runs/{run_id}/export")
def export_report_run(
    report_id: uuid.UUID,
    run_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_READ))],
    fmt: Annotated[
        Literal["json", "csv", "docx", "pdf", "xlsx"], Query(alias="format")
    ] = "json",
) -> Response:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run = service.get_run(report, run_id)
    return _export(report, run, fmt)


@router.get("/{report_id}/export")
def export_latest_report(
    report_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_READ))],
    fmt: Annotated[
        Literal["json", "csv", "docx", "pdf", "xlsx"], Query(alias="format")
    ] = "json",
) -> Response:
    report = service.get_report(
        ctx.db, organization_id=ctx.organization.id, report_id=report_id
    )
    run = service.latest_run(report)
    if run is None:
        raise NotFoundError("Aucune exécution disponible pour ce rapport.")
    return _export(report, run, fmt)


def _export(
    report: Report, run: ReportRun, fmt: Literal["json", "csv", "docx", "pdf", "xlsx"]
) -> Response:
    if fmt in {"docx", "pdf", "xlsx"}:
        return Response(
            content=service.export_document(report, run, fmt),
            media_type=FORMAT_MIME[fmt],
            headers={
                "Content-Disposition": (
                    f'attachment; filename="{service.download_name(report, run, fmt)}"'
                )
            },
        )
    if fmt == "csv":
        return Response(
            content=service.export_csv(report, run),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="{service.download_name(report, run, "csv")}"'
                )
            },
        )
    return Response(
        content=json.dumps(
            service.export_dict(report, run), ensure_ascii=False, default=str
        ),
        media_type="application/json",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{service.download_name(report, run, "json")}"'
            )
        },
    )
