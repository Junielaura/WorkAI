import csv
import io
import uuid
from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.modules.dashboards import service as dashboards_service
from app.modules.deliverables import renderers as deliverable_renderers
from app.modules.documents import service as documents_service
from app.modules.notifications import service as notifications_service
from app.modules.reports.models import Report, ReportRun
from app.modules.reports.schemas import (
    ReportDetail,
    ReportRunOut,
    ReportRunSummary,
    ReportSummary,
    ReportUpdate,
)

GENERATOR = "deterministic-report-v1"
FREQUENCIES = {"daily", "weekly", "monthly"}
FREQUENCY_LABELS = {"daily": "quotidien", "weekly": "hebdomadaire", "monthly": "mensuel"}
FRESHNESS_DAYS = {
    "daily": settings.REPORT_FRESHNESS_DAYS_DAILY,
    "weekly": settings.REPORT_FRESHNESS_DAYS_WEEKLY,
    "monthly": settings.REPORT_FRESHNESS_DAYS_MONTHLY,
}


# ---------------------------------------------------------------------------
# Periods and scheduling
# ---------------------------------------------------------------------------


def _now(now: datetime | None = None) -> datetime:
    value = now or datetime.now(UTC)
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError) as exc:
        raise AppError("Fuseau horaire invalide") from exc


def resolve_period(
    frequency: str, timezone: str, now: datetime | None = None
) -> tuple[date, date]:
    zone = _zone(timezone)
    current = _now(now).astimezone(zone).date()
    if frequency == "daily":
        target = current - timedelta(days=1)
        return target, target
    if frequency == "weekly":
        monday = current - timedelta(days=current.weekday())
        start = monday - timedelta(days=7)
        return start, start + timedelta(days=6)
    if frequency == "monthly":
        first_this_month = current.replace(day=1)
        end = first_this_month - timedelta(days=1)
        return end.replace(day=1), end
    raise AppError("Fréquence de rapport invalide")


def next_run_at(
    frequency: str, timezone: str, now: datetime | None = None
) -> datetime:
    zone = _zone(timezone)
    local = _now(now).astimezone(zone)
    if frequency == "daily":
        target = local.date() + timedelta(days=1)
    elif frequency == "weekly":
        target = local.date() + timedelta(days=7 - local.weekday())
    elif frequency == "monthly":
        target = (
            date(local.year + 1, 1, 1)
            if local.month == 12
            else date(local.year, local.month + 1, 1)
        )
    else:
        raise AppError("Fréquence de rapport invalide")
    local_midnight = datetime.combine(target, dt_time.min, tzinfo=zone)
    return local_midnight.astimezone(UTC)


def _freshness_days(frequency: str) -> int:
    return FRESHNESS_DAYS.get(frequency, FRESHNESS_DAYS["monthly"])


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------


def _report_query():
    return select(Report).options(selectinload(Report.runs))


def list_reports(
    db: Session, *, organization_id: uuid.UUID, limit: int = 50
) -> list[Report]:
    return list(
        db.execute(
            _report_query()
            .where(Report.organization_id == organization_id)
            .order_by(Report.updated_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def get_report(
    db: Session, *, organization_id: uuid.UUID, report_id: uuid.UUID
) -> Report:
    report = db.execute(
        _report_query().where(
            Report.id == report_id, Report.organization_id == organization_id
        )
    ).scalar_one_or_none()
    if report is None:
        raise NotFoundError("Rapport introuvable")
    return report


def _validate_sources(
    db: Session,
    *,
    organization_id: uuid.UUID,
    document_ids: list[uuid.UUID],
    dashboard_id: uuid.UUID | None,
) -> None:
    for document_id in document_ids:
        documents_service.get_document(db, organization_id, document_id)
    if dashboard_id is not None:
        dashboards_service.get_dashboard(
            db, organization_id=organization_id, dashboard_id=dashboard_id
        )


def create_report(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    title: str,
    description: str | None,
    frequency: str,
    timezone: str,
    document_ids: list[uuid.UUID],
    dashboard_id: uuid.UUID | None,
    compare_previous: bool,
    schedule_enabled: bool,
) -> Report:
    from app.modules.billing import quotas

    quotas.check_quota(db, organization_id, "reports", 1)
    _validate_sources(
        db,
        organization_id=organization_id,
        document_ids=document_ids,
        dashboard_id=dashboard_id,
    )
    clean_title = title.strip()[:255] or "Rapport"
    report = Report(
        organization_id=organization_id,
        user_id=user_id,
        title=clean_title,
        description=(description.strip() or None) if description else None,
        status="draft",
        frequency=frequency,
        timezone=timezone,
        document_ids=[str(document_id) for document_id in document_ids],
        dashboard_id=dashboard_id,
        compare_previous=compare_previous,
        schedule_enabled=schedule_enabled,
        next_run_at=next_run_at(frequency, timezone) if schedule_enabled else None,
    )
    db.add(report)
    db.flush()
    return report


def update_report(db: Session, report: Report, payload: ReportUpdate) -> Report:
    if report.status == "archived":
        raise AppError("Un rapport archivé ne peut plus être modifié.")
    if payload.title is not None:
        report.title = payload.title.strip()[:255]
    if payload.description is not None:
        report.description = payload.description.strip() or None
    if payload.frequency is not None:
        report.frequency = payload.frequency
    if payload.timezone is not None:
        report.timezone = payload.timezone
    if payload.compare_previous is not None:
        report.compare_previous = payload.compare_previous
    if payload.schedule_enabled is not None:
        report.schedule_enabled = payload.schedule_enabled

    document_ids = (
        payload.document_ids
        if payload.document_ids is not None
        else [uuid.UUID(str(item)) for item in report.document_ids]
    )
    dashboard_id = (
        payload.dashboard_id
        if "dashboard_id" in payload.model_fields_set
        else report.dashboard_id
    )
    if not document_ids and dashboard_id is None:
        raise AppError("Sélectionnez au moins un document ou un dashboard.")
    _validate_sources(
        db,
        organization_id=report.organization_id,
        document_ids=document_ids,
        dashboard_id=dashboard_id,
    )
    report.document_ids = [str(document_id) for document_id in document_ids]
    report.dashboard_id = dashboard_id
    report.next_run_at = (
        next_run_at(report.frequency, report.timezone)
        if report.schedule_enabled
        else None
    )
    db.flush()
    return report


def delete_report(db: Session, report: Report) -> None:
    db.delete(report)
    db.flush()


# ---------------------------------------------------------------------------
# Runs
# ---------------------------------------------------------------------------


def get_run(report: Report, run_id: uuid.UUID) -> ReportRun:
    for run in report.runs:
        if run.id == run_id:
            return run
    raise NotFoundError("Exécution de rapport introuvable")


def sorted_runs(report: Report, *, limit: int | None = None) -> list[ReportRun]:
    runs = sorted(report.runs, key=lambda item: item.created_at, reverse=True)
    return runs if limit is None else runs[:limit]


def latest_run(report: Report) -> ReportRun | None:
    runs = sorted_runs(report, limit=1)
    return runs[0] if runs else None


def _previous_run(
    db: Session, report: Report, period_start: date
) -> ReportRun | None:
    return (
        db.execute(
            select(ReportRun)
            .where(
                ReportRun.report_id == report.id,
                ReportRun.period_end < period_start,
                ReportRun.status.in_(
                    ["review", "approved", "published", "archived"]
                ),
            )
            .order_by(ReportRun.period_end.desc(), ReportRun.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )


def trigger_run(
    db: Session,
    report: Report,
    *,
    period_start: date | None = None,
    period_end: date | None = None,
    now: datetime | None = None,
) -> tuple[ReportRun, bool]:
    if report.status == "archived":
        raise AppError("Un rapport archivé ne peut plus être exécuté.")
    current = _now(now)
    if period_start is None:
        start, end = resolve_period(report.frequency, report.timezone, current)
    else:
        if period_end is None:
            raise AppError("Indiquez une date de fin.")
        start, end = period_start, period_end
    if start > end:
        raise AppError("La date de début doit précéder la date de fin.")

    idempotency_key = f"{report.id}:{start.isoformat()}:{end.isoformat()}"
    existing = db.execute(
        select(ReportRun).where(ReportRun.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing is not None and existing.status != "failed":
        return existing, False

    if existing is None:
        highest = db.execute(
            select(func.max(ReportRun.run_number)).where(
                ReportRun.report_id == report.id
            )
        ).scalar()
        run = ReportRun(
            report_id=report.id,
            organization_id=report.organization_id,
            run_number=int(highest or 0) + 1,
            attempt=1,
            period_start=start,
            period_end=end,
            status="generating",
            idempotency_key=idempotency_key,
            checks={},
            content={},
            generator=GENERATOR,
        )
        db.add(run)
        db.flush()
    else:
        run = existing
        run.attempt += 1
        run.status = "generating"
        run.error_message = None
        run.generated_at = None
        run.checks = {}
        run.content = {}

    report.status = "generating"
    report.error_message = None
    db.flush()

    try:
        content = _build_content(db, report, run, start, end, current)
    except AppError as exc:
        run.status = "failed"
        run.error_message = exc.message
        run.checks = {
            "complete": False,
            "fresh": False,
            "source_total": len(report.document_ids)
            + (1 if report.dashboard_id else 0),
            "source_available": 0,
            "warnings": [exc.message],
        }
        run.content = {}
        run.generated_at = current
        report.status = "failed"
        report.error_message = exc.message
        notifications_service.create(
            db,
            organization_id=report.organization_id,
            user_id=report.user_id,
            kind="report.failed",
            title="Échec de génération du rapport",
            body=f"Le rapport « {report.title} » n'a pas pu être généré : {exc.message}",
            resource_type="report_run",
            resource_id=str(run.id),
        )
    else:
        run.status = "review"
        run.content = content
        run.checks = content["checks"]
        run.generated_at = current
        run.error_message = None
        report.status = "review"
        report.error_message = None
        notifications_service.create(
            db,
            organization_id=report.organization_id,
            user_id=report.user_id,
            kind="report.ready",
            title="Rapport prêt pour validation",
            body=(
                f"Le rapport « {report.title} » ({start.isoformat()} → "
                f"{end.isoformat()}) est prêt à être contrôlé."
            ),
            resource_type="report_run",
            resource_id=str(run.id),
        )

    report.last_run_at = current
    report.next_run_at = (
        next_run_at(report.frequency, report.timezone, current)
        if report.schedule_enabled
        else None
    )
    db.flush()
    return run, existing is None


def _build_content(
    db: Session,
    report: Report,
    run: ReportRun,
    period_start: date,
    period_end: date,
    now: datetime,
) -> dict[str, Any]:
    warnings: list[str] = []
    threshold = _freshness_days(report.frequency)
    sources: list[dict[str, Any]] = []
    documents_fresh = True

    for raw_id in report.document_ids:
        try:
            document = documents_service.get_document(
                db, report.organization_id, uuid.UUID(str(raw_id))
            )
        except NotFoundError:
            warnings.append(f"Document source introuvable ({raw_id}).")
            continue
        version = documents_service.latest_version(db, document)
        if (
            version is None
            or document.status != "ready"
            or version.status != "ready"
        ):
            warnings.append(f"Source « {document.title} » indisponible ou non traitée.")
            continue
        processed_at = version.processed_at or document.processed_at
        processed = _aware(processed_at) if processed_at else None
        age_days = (now - processed).days if processed else None
        fresh = age_days is not None and age_days <= threshold
        if not fresh:
            documents_fresh = False
            warnings.append(
                f"Source « {document.title} » peu fraîche"
                f"{f' ({age_days} jours)' if age_days is not None else ''}."
            )
        sources.append(
            {
                "document_id": str(document.id),
                "title": document.title,
                "source_filename": document.source_filename,
                "extension": document.extension,
                "version_number": version.version_number,
                "status": document.status,
                "processed_at": processed.isoformat() if processed else None,
                "age_days": age_days,
                "fresh": fresh,
            }
        )

    dashboard_info: dict[str, Any] | None = None
    kpis: list[dict[str, Any]] = []
    dashboard_available = 0
    dashboard_fresh = True
    if report.dashboard_id is not None:
        try:
            dashboard = dashboards_service.get_dashboard(
                db,
                organization_id=report.organization_id,
                dashboard_id=report.dashboard_id,
            )
        except NotFoundError:
            warnings.append("Tableau de bord source introuvable.")
        else:
            dashboard_available = 1
            dashboard_info = {
                "id": str(dashboard.id),
                "title": dashboard.title,
                "kpi_count": len(dashboard.kpis),
            }
            for kpi in dashboard.kpis:
                item = dashboards_service.kpi_out(kpi).model_dump(mode="json")
                computed = _aware(kpi.computed_at) if kpi.computed_at else None
                age_days = (now - computed).days if computed else None
                if item["status"] == "stale" or (
                    age_days is not None and age_days > threshold
                ):
                    dashboard_fresh = False
                    warnings.append(
                        f"Indicateur « {kpi.name} » peu frais"
                        f"{f' ({age_days} jours)' if age_days is not None else ''}."
                    )
                kpis.append(item)

    source_total = len(report.document_ids) + (1 if report.dashboard_id else 0)
    source_available = len(sources) + dashboard_available
    if source_available == 0:
        raise AppError("Aucune source exploitable pour la période demandée.")

    previous = _previous_run(db, report, period_start) if report.compare_previous else None
    previous_kpis: dict[str, dict[str, Any]] = {}
    if previous is not None:
        previous_kpis = {
            str(item["id"]): item
            for item in (previous.content or {}).get("kpis", [])
            if "id" in item
        }
    for item in kpis:
        previous_item = previous_kpis.get(str(item["id"]))
        previous_value = previous_item.get("value") if previous_item else None
        item["previous_report_value"] = previous_value
        item["report_delta"] = (
            round(item["value"] - previous_value, 6)
            if item.get("value") is not None and previous_value is not None
            else None
        )

    complete = source_available == source_total
    fresh = documents_fresh and dashboard_fresh
    checks = {
        "complete": complete,
        "fresh": fresh,
        "source_total": source_total,
        "source_available": source_available,
        "warnings": warnings,
    }

    highlights = [
        f"Rapport « {report.title} » — période analysée : "
        f"{period_start.isoformat()} → {period_end.isoformat()} "
        f"({FREQUENCY_LABELS.get(report.frequency, report.frequency)}).",
        f"{source_available}/{source_total} sources disponibles.",
        f"{len(kpis)} indicateur(s) KPI inclus.",
    ]
    for item in kpis:
        label = f"{item['name']} : {_fmt_number(item.get('value'))}"
        if item.get("unit"):
            label += f" {item['unit']}"
        if item.get("delta_pct") is not None:
            label += f" ({item['delta_pct']:+.2f} % vs période précédente)"
        elif item.get("report_delta") is not None:
            label += f" (Δ {_fmt_number(item['report_delta'])} vs rapport précédent)"
        highlights.append(label)

    return {
        "generator": GENERATOR,
        "generated_at": now.isoformat(),
        "report": {
            "id": str(report.id),
            "title": report.title,
            "description": report.description,
            "frequency": report.frequency,
            "timezone": report.timezone,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "compare_previous": report.compare_previous,
            "dashboard_id": str(report.dashboard_id) if report.dashboard_id else None,
        },
        "checks": checks,
        "dashboard": dashboard_info,
        "sources": sources,
        "kpis": kpis,
        "previous_run": (
            {
                "id": str(previous.id),
                "period_start": previous.period_start.isoformat(),
                "period_end": previous.period_end.isoformat(),
            }
            if previous is not None
            else None
        ),
        "highlights": highlights,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------


def approve_run(
    db: Session,
    report: Report,
    run: ReportRun,
    *,
    user_id: uuid.UUID,
    comment: str | None = None,
) -> ReportRun:
    if run.status != "review":
        raise AppError("Seul un rapport en revue peut être approuvé.")
    now = datetime.now(UTC)
    run.status = "approved"
    run.approved_by = user_id
    run.approved_at = now
    if comment is not None:
        run.comment = comment.strip() or None
    report.status = "approved"
    notifications_service.create(
        db,
        organization_id=report.organization_id,
        user_id=report.user_id,
        kind="report.approved",
        title="Rapport approuvé",
        body=(
            f"Le rapport « {report.title} » ({run.period_start.isoformat()} → "
            f"{run.period_end.isoformat()}) a été approuvé."
        ),
        resource_type="report_run",
        resource_id=str(run.id),
    )
    db.flush()
    return run


def reject_run(
    db: Session,
    report: Report,
    run: ReportRun,
    *,
    user_id: uuid.UUID,
    comment: str | None = None,
) -> ReportRun:
    if run.status != "review":
        raise AppError("Seul un rapport en revue peut être rejeté.")
    now = datetime.now(UTC)
    run.status = "rejected"
    run.rejected_by = user_id
    run.rejected_at = now
    if comment is not None:
        run.comment = comment.strip() or None
    report.status = "rejected"
    notifications_service.create(
        db,
        organization_id=report.organization_id,
        user_id=report.user_id,
        kind="report.rejected",
        title="Rapport rejeté",
        body=(
            f"Le rapport « {report.title} » ({run.period_start.isoformat()} → "
            f"{run.period_end.isoformat()}) a été rejeté."
        ),
        resource_type="report_run",
        resource_id=str(run.id),
    )
    db.flush()
    return run


def publish_run(
    db: Session, report: Report, run: ReportRun, *, user_id: uuid.UUID
) -> ReportRun:
    if run.status != "approved":
        raise AppError("Seul un rapport approuvé peut être publié.")
    now = datetime.now(UTC)
    run.status = "published"
    run.published_by = user_id
    run.published_at = now
    report.status = "published"
    notifications_service.create(
        db,
        organization_id=report.organization_id,
        user_id=report.user_id,
        kind="report.published",
        title="Rapport publié",
        body=(
            f"Le rapport « {report.title} » ({run.period_start.isoformat()} → "
            f"{run.period_end.isoformat()}) a été publié."
        ),
        resource_type="report_run",
        resource_id=str(run.id),
    )
    db.flush()
    return run


def archive_run(db: Session, report: Report, run: ReportRun) -> ReportRun:
    if run.status not in {"published", "rejected"}:
        raise AppError("Seul un rapport publié ou rejeté peut être archivé.")
    now = datetime.now(UTC)
    run.status = "archived"
    run.archived_at = now
    report.status = "archived"
    db.flush()
    return run


# ---------------------------------------------------------------------------
# Scheduling worker
# ---------------------------------------------------------------------------


def run_due_reports(db: Session, *, now: datetime | None = None) -> int:
    current = _now(now)
    due = list(
        db.execute(
            select(Report).where(
                Report.schedule_enabled.is_(True),
                Report.next_run_at.is_not(None),
                Report.next_run_at <= current,
                Report.status != "archived",
            )
        )
        .scalars()
        .all()
    )
    count = 0
    for report in due:
        try:
            trigger_run(db, report, now=current)
        except AppError:
            continue
        count += 1
    return count


# ---------------------------------------------------------------------------
# Serialization and exports
# ---------------------------------------------------------------------------


def run_summary(run: ReportRun) -> ReportRunSummary:
    return ReportRunSummary(
        id=run.id,
        report_id=run.report_id,
        run_number=run.run_number,
        attempt=run.attempt,
        period_start=run.period_start,
        period_end=run.period_end,
        status=run.status,
        checks=run.checks or {},
        generator=run.generator,
        generated_at=run.generated_at,
        error_message=run.error_message,
        comment=run.comment,
        approved_by=run.approved_by,
        approved_at=run.approved_at,
        rejected_by=run.rejected_by,
        rejected_at=run.rejected_at,
        published_by=run.published_by,
        published_at=run.published_at,
        archived_at=run.archived_at,
        created_at=run.created_at,
    )


def run_out(run: ReportRun) -> ReportRunOut:
    return ReportRunOut(**run_summary(run).model_dump(), content=run.content or {})


def report_summary(report: Report) -> ReportSummary:
    latest = latest_run(report)
    return ReportSummary(
        id=report.id,
        title=report.title,
        description=report.description,
        status=report.status,
        frequency=report.frequency,
        timezone=report.timezone,
        document_ids=[uuid.UUID(str(item)) for item in report.document_ids],
        dashboard_id=report.dashboard_id,
        compare_previous=report.compare_previous,
        schedule_enabled=report.schedule_enabled,
        next_run_at=report.next_run_at,
        last_run_at=report.last_run_at,
        latest_run=run_summary(latest) if latest is not None else None,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


def report_detail(report: Report) -> ReportDetail:
    summary = report_summary(report)
    return ReportDetail(
        **summary.model_dump(),
        runs=[
            run_summary(run)
            for run in sorted_runs(report, limit=settings.REPORT_HISTORY_LIMIT)
        ],
    )


def export_dict(report: Report, run: ReportRun) -> dict[str, Any]:
    return {
        "generator": run.generator,
        "generated_at": run.generated_at.isoformat() if run.generated_at else None,
        "run": run_out(run).model_dump(mode="json"),
        "checks": run.checks or {},
        "content": run.content or {},
        "report": {
            "id": str(report.id),
            "title": report.title,
            "status": report.status,
        },
    }


def export_csv(report: Report, run: ReportRun) -> str:
    content = run.content or {}
    checks = run.checks or {}
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["Section", "Détail"])
    writer.writerow(["Rapport", report.title])
    writer.writerow(
        ["Période", f"{run.period_start.isoformat()} → {run.period_end.isoformat()}"]
    )
    writer.writerow(["Fréquence", report.frequency])
    writer.writerow(["Fuseau horaire", report.timezone])
    writer.writerow(["Statut", run.status])
    writer.writerow(["Complétude", "oui" if checks.get("complete") else "non"])
    writer.writerow(["Fraîcheur", "oui" if checks.get("fresh") else "non"])
    writer.writerow(
        [
            "Sources disponibles",
            f"{checks.get('source_available', 0)}/{checks.get('source_total', 0)}",
        ]
    )
    for source in content.get("sources", []):
        writer.writerow(
            [
                "Source",
                f"{source.get('title')} (v{source.get('version_number')}, "
                f"{source.get('status')})",
            ]
        )
    for kpi in content.get("kpis", []):
        value = _fmt_number(kpi.get("value"))
        unit = f" {kpi.get('unit')}" if kpi.get("unit") else ""
        writer.writerow(["KPI", f"{kpi.get('name')} = {value}{unit}"])
    for highlight in content.get("highlights", []):
        writer.writerow(["Synthèse", highlight])
    for warning in content.get("warnings", []):
        writer.writerow(["Alerte", warning])
    return "\ufeff" + buffer.getvalue()


def export_spec(report: Report, run: ReportRun) -> dict[str, Any]:
    content = run.content or {}
    checks = run.checks or {}
    sections: list[dict[str, Any]] = []

    highlights = [str(item) for item in content.get("highlights", [])]
    if highlights:
        sections.append(
            {
                "heading": "Synthèse",
                "kind": "bullets",
                "bullets": highlights,
            }
        )

    sections.append(
        {
            "heading": "Contrôles de complétude et de fraîcheur",
            "kind": "table",
            "columns": ["Contrôle", "Résultat"],
            "rows": [
                ["Complétude", "Oui" if checks.get("complete") else "Non"],
                ["Fraîcheur", "Oui" if checks.get("fresh") else "Non"],
                [
                    "Sources disponibles",
                    f"{checks.get('source_available', 0)}/{checks.get('source_total', 0)}",
                ],
                ["Statut d'exécution", str(run.status)],
            ],
        }
    )

    sources = content.get("sources", [])
    if sources:
        sections.append(
            {
                "heading": "Sources documentaires",
                "kind": "table",
                "columns": ["Document", "Version", "Statut", "Fraîcheur", "Âge (jours)"],
                "rows": [
                    [
                        item.get("title", "Document"),
                        item.get("version_number"),
                        item.get("status"),
                        "Oui" if item.get("fresh") else "Non",
                        item.get("age_days"),
                    ]
                    for item in sources
                ],
            }
        )

    kpis = content.get("kpis", [])
    if kpis:
        sections.append(
            {
                "heading": "Indicateurs clés",
                "kind": "table",
                "columns": ["Indicateur", "Valeur", "Unité", "Formule", "Δ vs période précédente"],
                "rows": [
                    [
                        item.get("name"),
                        _fmt_number(item.get("value")),
                        item.get("unit") or "",
                        item.get("formula") or "",
                        (
                            f"{item['delta_pct']:+.2f} %"
                            if item.get("delta_pct") is not None
                            else _fmt_number(item.get("report_delta"))
                        ),
                    ]
                    for item in kpis
                ],
            }
        )

    warnings = [str(item) for item in content.get("warnings", [])]
    if warnings:
        sections.append(
            {"heading": "Alertes", "kind": "bullets", "bullets": warnings}
        )

    sections.append(
        {
            "heading": "Traçabilité",
            "kind": "table",
            "columns": ["Élément", "Valeur"],
            "rows": [
                ["Générateur", run.generator],
                [
                    "Généré le",
                    run.generated_at.isoformat() if run.generated_at else "",
                ],
                ["Période", f"{run.period_start.isoformat()} → {run.period_end.isoformat()}"],
                ["Fuseau horaire", report.timezone],
            ],
        }
    )

    return {
        "title": report.title,
        "template": {
            "name": f"Rapport {FREQUENCY_LABELS.get(report.frequency, report.frequency)}",
            "version": "1.0",
        },
        "generator": {"provider": "deterministic", "model": run.generator},
        "sections": sections,
        "sources": [],
    }


def export_document(report: Report, run: ReportRun, fmt: str) -> bytes:
    return deliverable_renderers.render(export_spec(report, run), fmt)


def download_name(report: Report, run: ReportRun, extension: str) -> str:
    base = f"rapport-{report.title}".replace(" ", "-").replace("/", "-")
    return f"{base[:80]}-{run.run_number}.{extension}"


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _fmt_number(value: Any) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:.2f}"
