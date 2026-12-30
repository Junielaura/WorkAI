import csv
import io
import math
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from itertools import islice
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.modules.dashboards.models import (
    Dashboard,
    DashboardDataset,
    DashboardKpi,
)
from app.modules.dashboards.schemas import (
    ColumnProfile,
    DashboardDetail,
    DashboardSummary,
    DatasetOut,
    KpiOut,
    KpiSeriesPoint,
    KpiSpec,
)
from app.modules.documents import service as documents_service
from app.modules.documents.models import DocumentVersion
from app.services.storage import resolve_path

GENERATOR = "deterministic-v1"
TABULAR_EXTENSIONS = {".csv", ".xlsx"}
NUMERIC_AGGREGATIONS = {"sum", "avg", "min", "max"}
AGGREGATION_LABELS = {
    "sum": "SUM",
    "avg": "AVG",
    "min": "MIN",
    "max": "MAX",
    "count": "COUNT",
    "count_distinct": "COUNT_DISTINCT",
}
GRANULARITY_LABELS = {"year": "Année", "quarter": "Trimestre", "month": "Mois"}
OPERATOR_LABELS = {
    "eq": "=",
    "neq": "!=",
    "gt": ">",
    "gte": ">=",
    "lt": "<",
    "lte": "<=",
    "contains": "CONTAINS",
    "in": "IN",
}
PERIOD_PATTERNS = {
    "year": re.compile(r"^\d{4}$"),
    "quarter": re.compile(r"^\d{4}-Q[1-4]$"),
    "month": re.compile(r"^\d{4}-(0[1-9]|1[0-2])$"),
}


@dataclass
class TabularData:
    columns: list[str]
    rows: list[list[Any]]
    sheet_name: str | None


# ---------------------------------------------------------------------------
# Dashboards
# ---------------------------------------------------------------------------


def _dashboard_query():
    return select(Dashboard).options(
        selectinload(Dashboard.datasets),
        selectinload(Dashboard.kpis).selectinload(DashboardKpi.dataset),
    )


def list_dashboards(
    db: Session, *, organization_id: uuid.UUID
) -> list[Dashboard]:
    return list(
        db.execute(
            _dashboard_query()
            .where(Dashboard.organization_id == organization_id)
            .order_by(Dashboard.updated_at.desc())
        )
        .scalars()
        .all()
    )


def get_dashboard(
    db: Session, *, organization_id: uuid.UUID, dashboard_id: uuid.UUID
) -> Dashboard:
    dashboard = db.execute(
        _dashboard_query().where(
            Dashboard.id == dashboard_id,
            Dashboard.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if dashboard is None:
        raise NotFoundError("Dashboard not found")
    return dashboard


def create_dashboard(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    title: str,
    description: str | None,
) -> Dashboard:
    from app.modules.billing import quotas

    quotas.check_quota(db, organization_id, "dashboards", 1)
    clean_title = title.strip()[:255] or "Tableau de bord"
    dashboard = Dashboard(
        organization_id=organization_id,
        user_id=user_id,
        title=clean_title,
        description=(description.strip() or None) if description else None,
    )
    db.add(dashboard)
    db.flush()
    return dashboard


def delete_dashboard(db: Session, dashboard: Dashboard) -> None:
    db.delete(dashboard)
    db.flush()


def get_dataset(dashboard: Dashboard, dataset_id: uuid.UUID) -> DashboardDataset:
    for dataset in dashboard.datasets:
        if dataset.id == dataset_id:
            return dataset
    raise NotFoundError("Dataset not found")


def get_kpi(dashboard: Dashboard, kpi_id: uuid.UUID) -> DashboardKpi:
    for kpi in dashboard.kpis:
        if kpi.id == kpi_id:
            return kpi
    raise NotFoundError("KPI not found")


# ---------------------------------------------------------------------------
# Datasets
# ---------------------------------------------------------------------------


def create_dataset(
    db: Session,
    *,
    dashboard: Dashboard,
    document_id: uuid.UUID,
    sheet_name: str | None,
) -> DashboardDataset:
    if len(dashboard.datasets) >= settings.DASHBOARD_MAX_DATASETS:
        raise AppError(
            f"Maximum {settings.DASHBOARD_MAX_DATASETS} jeux de données par tableau de bord."
        )
    document = documents_service.get_document(
        db, dashboard.organization_id, document_id
    )
    if document.status != "ready":
        raise AppError(f"Le document « {document.title} » n'est pas prêt.")
    if document.extension not in TABULAR_EXTENSIONS:
        raise AppError(
            "Seuls les fichiers CSV et XLSX peuvent alimenter un tableau de bord."
        )
    version = documents_service.latest_version(db, document)
    if version is None or version.status != "ready":
        raise AppError("Aucune version exploitable pour ce document.")

    table = read_table(
        storage_key=version.storage_key,
        extension=document.extension,
        sheet_name=sheet_name,
    )
    profiles, missing_total = _profile(table.columns, table.rows)
    dataset = DashboardDataset(
        dashboard_id=dashboard.id,
        organization_id=dashboard.organization_id,
        document_id=document.id,
        document_version_id=version.id,
        document_title=document.title,
        extension=document.extension,
        version_number=version.version_number,
        sheet_name=table.sheet_name,
        row_count=len(table.rows),
        column_count=len(table.columns),
        missing_total=missing_total,
        columns=profiles,
        preview_rows=_preview_rows(table.rows),
        status="fresh",
        computed_at=datetime.now(UTC),
    )
    db.add(dataset)
    db.flush()
    return dataset


def delete_dataset(db: Session, dashboard: Dashboard, dataset: DashboardDataset) -> None:
    for kpi in list(dashboard.kpis):
        if kpi.dataset_id == dataset.id:
            db.delete(kpi)
    dashboard.datasets.remove(dataset)
    db.delete(dataset)
    db.flush()


def dataset_table(db: Session, dataset: DashboardDataset) -> TabularData:
    version = db.get(DocumentVersion, dataset.document_version_id)
    if version is None:
        raise AppError("La version source du jeu de données n'est plus disponible.")
    return read_table(
        storage_key=version.storage_key,
        extension=dataset.extension,
        sheet_name=dataset.sheet_name,
    )


def dataset_csv(db: Session, dataset: DashboardDataset) -> str:
    table = dataset_table(db, dataset)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(table.columns)
    for row in table.rows:
        writer.writerow([_cell_text(value) for value in row])
    return "\ufeff" + buffer.getvalue()


# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------


def create_kpi(
    db: Session,
    *,
    dashboard: Dashboard,
    user_id: uuid.UUID,
    dataset_id: uuid.UUID,
    name: str,
    definition: str,
    unit: str,
    period_label: str | None,
    spec: KpiSpec,
) -> DashboardKpi:
    if len(dashboard.kpis) >= settings.DASHBOARD_MAX_KPIS:
        raise AppError(
            f"Maximum {settings.DASHBOARD_MAX_KPIS} KPI par tableau de bord."
        )
    dataset = get_dataset(dashboard, dataset_id)
    spec_data = spec.model_dump(exclude_none=False)
    _validate_spec(spec, dataset)

    kpi = DashboardKpi(
        dashboard_id=dashboard.id,
        dataset_id=dataset.id,
        organization_id=dashboard.organization_id,
        created_by=user_id,
        name=name.strip()[:255],
        definition=definition.strip(),
        unit=unit.strip()[:32],
        period=(period_label.strip()[:128] if period_label else _default_period(spec)),
        formula=_build_formula(spec),
        spec=_jsonable(spec_data),
        series=[],
    )
    db.add(kpi)
    db.flush()
    compute_kpi(db, kpi, dataset)
    return kpi


def update_kpi(
    db: Session,
    *,
    kpi: DashboardKpi,
    dataset: DashboardDataset,
    name: str | None,
    definition: str | None,
    unit: str | None,
    period_label: str | None,
    spec: KpiSpec | None,
) -> DashboardKpi:
    if spec is not None:
        _validate_spec(spec, dataset)
        kpi.spec = _jsonable(spec.model_dump(exclude_none=False))
        kpi.formula = _build_formula(spec)
        if period_label is None:
            kpi.period = _default_period(spec)
    if name is not None:
        kpi.name = name.strip()[:255]
    if definition is not None:
        kpi.definition = definition.strip()
    if unit is not None:
        kpi.unit = unit.strip()[:32]
    if period_label is not None:
        kpi.period = period_label.strip()[:128]
    db.flush()
    compute_kpi(db, kpi, dataset)
    return kpi


def delete_kpi(db: Session, dashboard: Dashboard, kpi: DashboardKpi) -> None:
    dashboard.kpis.remove(kpi)
    db.delete(kpi)
    db.flush()


def compute_kpi(
    db: Session, kpi: DashboardKpi, dataset: DashboardDataset
) -> DashboardKpi:
    spec = KpiSpec.model_validate(kpi.spec)
    _validate_spec(spec, dataset)
    table = dataset_table(db, dataset)
    index = _column_index(table.columns)

    rows = [row for row in table.rows if _passes_filters(row, spec, index)]
    period_column = index[spec.period.column] if spec.period else None
    current_rows = rows
    if spec.period is not None and period_column is not None:
        target = spec.period.value
        current_rows = [
            row
            for row in rows
            if (parsed := _parse_date(row[period_column])) is not None
            and _period_key(parsed, spec.period.granularity) == target
        ]

    value = _aggregate(current_rows, index[spec.column], spec.aggregation)
    previous_value: float | None = None
    delta: float | None = None
    delta_pct: float | None = None
    if spec.period is not None and spec.period.compare_previous and period_column is not None:
        previous_key = _previous_period_key(
            spec.period.value, spec.period.granularity
        )
        previous_rows = [
            row
            for row in rows
            if (parsed := _parse_date(row[period_column])) is not None
            and _period_key(parsed, spec.period.granularity) == previous_key
        ]
        try:
            previous_value = _aggregate(
                previous_rows, index[spec.column], spec.aggregation
            )
        except AppError:
            previous_value = None
        if previous_value is not None:
            delta = round(value - previous_value, 6)
            if previous_value != 0:
                delta_pct = round(delta / abs(previous_value) * 100, 6)

    series: list[dict[str, Any]] = []
    if spec.group_by is not None:
        series = _series(
            current_rows,
            index[spec.group_by],
            index[spec.column],
            spec.aggregation,
        )

    kpi.value = value
    kpi.previous_value = previous_value
    kpi.delta = delta
    kpi.delta_pct = delta_pct
    kpi.series = _jsonable(series)
    kpi.row_count = len(current_rows)
    kpi.status = "fresh"
    kpi.computed_at = datetime.now(UTC)
    db.flush()
    return kpi


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


def dashboard_summary(dashboard: Dashboard) -> DashboardSummary:
    return DashboardSummary(
        id=dashboard.id,
        title=dashboard.title,
        description=dashboard.description,
        dataset_count=len(dashboard.datasets),
        kpi_count=len(dashboard.kpis),
        created_at=dashboard.created_at,
        updated_at=dashboard.updated_at,
    )


def dataset_out(dataset: DashboardDataset) -> DatasetOut:
    return DatasetOut(
        id=dataset.id,
        dashboard_id=dataset.dashboard_id,
        document_id=dataset.document_id,
        document_title=dataset.document_title,
        extension=dataset.extension,
        version_number=dataset.version_number,
        sheet_name=dataset.sheet_name,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        missing_total=dataset.missing_total,
        columns=[ColumnProfile(**profile) for profile in dataset.columns],
        preview_rows=dataset.preview_rows,
        status=dataset.status,
        computed_at=dataset.computed_at,
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
    )


def kpi_out(kpi: DashboardKpi) -> KpiOut:
    dataset = kpi.dataset
    status = kpi.status
    if (
        status == "fresh"
        and kpi.computed_at is not None
        and _naive(dataset.updated_at) > _naive(kpi.computed_at)
    ):
        status = "stale"
    return KpiOut(
        id=kpi.id,
        dashboard_id=kpi.dashboard_id,
        dataset_id=kpi.dataset_id,
        name=kpi.name,
        definition=kpi.definition,
        unit=kpi.unit,
        period=kpi.period,
        formula=kpi.formula,
        spec=kpi.spec,
        value=kpi.value,
        previous_value=kpi.previous_value,
        delta=kpi.delta,
        delta_pct=kpi.delta_pct,
        series=[KpiSeriesPoint(**point) for point in kpi.series],
        row_count=kpi.row_count,
        status=status,
        computed_at=kpi.computed_at,
        source_document_id=dataset.document_id,
        source_document_title=dataset.document_title,
        created_at=kpi.created_at,
        updated_at=kpi.updated_at,
    )


def dashboard_detail(dashboard: Dashboard) -> DashboardDetail:
    summary = dashboard_summary(dashboard)
    return DashboardDetail(
        **summary.model_dump(),
        datasets=[dataset_out(dataset) for dataset in dashboard.datasets],
        kpis=[kpi_out(kpi) for kpi in dashboard.kpis],
    )


def dashboard_export(dashboard: Dashboard) -> dict[str, Any]:
    summary = dashboard_summary(dashboard)
    return {
        "dashboard": summary.model_dump(mode="json"),
        "datasets": [
            dataset_out(dataset).model_dump(mode="json")
            for dataset in dashboard.datasets
        ],
        "kpis": [kpi_out(kpi).model_dump(mode="json") for kpi in dashboard.kpis],
        "generator": GENERATOR,
        "generated_at": datetime.now(UTC).isoformat(),
    }


def dashboard_export_csv(dashboard: Dashboard) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "Indicateur",
            "Définition",
            "Formule",
            "Unité",
            "Période",
            "Valeur",
            "Valeur précédente",
            "Variation",
            "Variation %",
            "Fraîcheur",
            "Calculé le",
            "Source",
        ]
    )
    for kpi in dashboard.kpis:
        item = kpi_out(kpi)
        writer.writerow(
            [
                item.name,
                item.definition,
                item.formula,
                item.unit,
                item.period,
                _number_text(item.value),
                _number_text(item.previous_value),
                _number_text(item.delta),
                _number_text(item.delta_pct),
                item.status,
                item.computed_at.isoformat() if item.computed_at else "",
                item.source_document_title,
            ]
        )
    return "\ufeff" + buffer.getvalue()


def dataset_csv_name(dataset: DashboardDataset) -> str:
    base = re.sub(r"[^0-9A-Za-zÀ-ÖØ-öø-ÿ]+", "-", dataset.document_title).strip("-")
    base = base[:80] or "jeu-de-donnees"
    return f"{base}{dataset.extension}"


# ---------------------------------------------------------------------------
# Tabular reading and profiling
# ---------------------------------------------------------------------------


def read_table(*, storage_key: str, extension: str, sheet_name: str | None) -> TabularData:
    path = resolve_path(storage_key)
    if extension == ".csv":
        raw_columns, raw_rows = _read_csv(path)
        resolved_sheet = None
    elif extension == ".xlsx":
        raw_columns, raw_rows, resolved_sheet = _read_xlsx(path, sheet_name)
    else:
        raise AppError(
            "Seuls les fichiers CSV et XLSX peuvent alimenter un tableau de bord."
        )
    columns = _normalize_header(raw_columns)
    rows = _normalize_rows(raw_rows, len(columns))
    if not columns:
        raise AppError("Le fichier ne contient aucun tableau exploitable.")
    return TabularData(columns=columns, rows=rows, sheet_name=resolved_sheet)


def _read_csv(path: Path) -> tuple[list[Any], list[list[Any]]]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    raw_rows = list(islice(reader, settings.DASHBOARD_MAX_ROWS + 1))
    if not raw_rows:
        raise AppError("Le fichier CSV est vide.")
    return list(raw_rows[0]), [list(row) for row in raw_rows[1:]]


def _read_xlsx(
    path: Path, sheet_name: str | None
) -> tuple[list[Any], list[list[Any]], str]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name is not None:
            if sheet_name not in workbook.sheetnames:
                raise AppError(f"Feuille « {sheet_name} » introuvable.")
            worksheet = workbook[sheet_name]
        else:
            worksheet = workbook.worksheets[0]
        values = list(
            islice(
                worksheet.iter_rows(values_only=True),
                settings.DASHBOARD_MAX_ROWS + 1,
            )
        )
        if not values:
            raise AppError(f"La feuille « {worksheet.title} » est vide.")
        return list(values[0]), [list(row) for row in values[1:]], worksheet.title
    finally:
        workbook.close()


def _normalize_header(raw_header: list[Any]) -> list[str]:
    columns: list[str] = []
    seen: dict[str, int] = {}
    for position, cell in enumerate(raw_header):
        base = str(cell).strip() if cell is not None else ""
        base = base or f"Colonne {position + 1}"
        base = base[:255]
        if base in seen:
            seen[base] += 1
            name = f"{base} ({seen[base]})"
        else:
            seen[base] = 1
            name = base
        columns.append(name)
    return columns


def _normalize_rows(raw_rows: list[list[Any]], width: int) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for raw in raw_rows:
        row = list(raw[:width]) + [None] * max(0, width - len(raw))
        if all(_is_missing(value) for value in row):
            continue
        rows.append(row)
    return rows


def _profile(
    columns: list[str], rows: list[list[Any]]
) -> tuple[list[dict[str, Any]], int]:
    profiles: list[dict[str, Any]] = []
    missing_total = 0
    for position, key in enumerate(columns):
        values = [row[position] for row in rows if not _is_missing(row[position])]
        missing = len(rows) - len(values)
        missing_total += missing
        numeric = bool(values) and all(_to_number(value) is not None for value in values)
        is_date = bool(values) and all(_parse_date(value) is not None for value in values)
        kind = "numeric" if numeric else "date" if is_date else "text"
        profiles.append(
            {
                "key": key,
                "kind": kind,
                "missing": missing,
                "non_missing": len(values),
            }
        )
    return profiles, missing_total


def _preview_rows(rows: list[list[Any]]) -> list[list[Any]]:
    limit = settings.DASHBOARD_MAX_PREVIEW_ROWS
    return [[_cell_out(value) for value in row] for row in rows[:limit]]


def _cell_out(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return value if math.isfinite(value) else None
    return str(value)


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _number_text(value: float | None) -> str:
    return "" if value is None else str(value)


# ---------------------------------------------------------------------------
# KPI computation helpers
# ---------------------------------------------------------------------------


def _validate_spec(spec: KpiSpec, dataset: DashboardDataset) -> None:
    columns = {profile["key"]: profile for profile in dataset.columns}
    if spec.column not in columns:
        raise AppError(f"Colonne inconnue : {spec.column}")
    if spec.aggregation in NUMERIC_AGGREGATIONS:
        if columns[spec.column]["kind"] != "numeric":
            raise AppError(
                f"La colonne « {spec.column} » n'est pas numérique ; "
                f"l'agrégation {spec.aggregation} est impossible."
            )
    for item in spec.filters:
        if item.column not in columns:
            raise AppError(f"Colonne de filtre inconnue : {item.column}")
        if item.operator in {"gt", "gte", "lt", "lte"} and _to_number(item.value) is None:
            raise AppError(
                f"Le filtre « {item.operator} » exige une valeur numérique."
            )
        if item.operator == "in" and not isinstance(item.value, list):
            raise AppError("Le filtre « in » exige une liste de valeurs.")
    if spec.group_by is not None and spec.group_by not in columns:
        raise AppError(f"Colonne de regroupement inconnue : {spec.group_by}")
    if spec.period is not None:
        if spec.period.column not in columns:
            raise AppError(f"Colonne de période inconnue : {spec.period.column}")
        if columns[spec.period.column]["kind"] != "date":
            raise AppError(
                f"La colonne de période « {spec.period.column} » n'est pas une date."
            )
        pattern = PERIOD_PATTERNS[spec.period.granularity]
        if not pattern.match(spec.period.value):
            raise AppError(
                f"Période invalide « {spec.period.value} » pour la granularité "
                f"{spec.period.granularity}."
            )


def _column_index(columns: list[str]) -> dict[str, int]:
    return {key: position for position, key in enumerate(columns)}


def _passes_filters(row: list[Any], spec: KpiSpec, index: dict[str, int]) -> bool:
    for item in spec.filters:
        cell = row[index[item.column]]
        if not _matches(cell, item.operator, item.value):
            return False
    return True


def _matches(cell: Any, operator: str, target: Any) -> bool:
    if operator == "in":
        return any(_matches(cell, "eq", candidate) for candidate in target)
    if operator == "contains":
        return str(target).casefold() in str(cell).casefold()
    if operator in {"gt", "gte", "lt", "lte"}:
        left = _to_number(cell)
        right = _to_number(target)
        if left is None or right is None:
            return False
        if operator == "gt":
            return left > right
        if operator == "gte":
            return left >= right
        if operator == "lt":
            return left < right
        return left <= right

    left_number = _to_number(cell)
    right_number = _to_number(target)
    if left_number is not None and right_number is not None:
        equal = left_number == right_number
    else:
        equal = _normalize_text(cell) == _normalize_text(target)
    return equal if operator == "eq" else not equal


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().casefold()


def _aggregate(rows: list[list[Any]], column: int, aggregation: str) -> float:
    values = [row[column] for row in rows if not _is_missing(row[column])]
    if aggregation == "count":
        return float(len(values))
    if aggregation == "count_distinct":
        return float(len({_normalize_text(value) for value in values}))

    numbers = [number for value in values if (number := _to_number(value)) is not None]
    if not numbers:
        raise AppError(
            "Aucune valeur numérique exploitable pour calculer cet indicateur."
        )
    if aggregation == "sum":
        return round(sum(numbers), 6)
    if aggregation == "avg":
        return round(sum(numbers) / len(numbers), 6)
    if aggregation == "min":
        return round(min(numbers), 6)
    return round(max(numbers), 6)


def _series(
    rows: list[list[Any]],
    group_column: int,
    value_column: int,
    aggregation: str,
) -> list[dict[str, Any]]:
    buckets: dict[str, list[list[Any]]] = {}
    for row in rows:
        label = _group_label(row[group_column])
        buckets.setdefault(label, []).append(row)

    points: list[dict[str, Any]] = []
    for label, group_rows in buckets.items():
        try:
            value = _aggregate(group_rows, value_column, aggregation)
        except AppError:
            continue
        points.append({"label": label, "value": value})
    points.sort(key=lambda point: (-point["value"], point["label"].casefold()))
    return points[: settings.DASHBOARD_MAX_SERIES]


def _group_label(value: Any) -> str:
    if _is_missing(value):
        return "Non renseigné"
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()[:120]


def _default_period(spec: KpiSpec) -> str:
    if spec.period is None:
        return "Toutes périodes"
    label = GRANULARITY_LABELS[spec.period.granularity]
    return f"{label} {spec.period.value}"


def _build_formula(spec: KpiSpec) -> str:
    parts = [f"{AGGREGATION_LABELS[spec.aggregation]}({spec.column})"]
    if spec.filters:
        for item in spec.filters:
            parts.append(
                f"{item.column} {OPERATOR_LABELS[item.operator]} {_filter_text(item.value)}"
            )
    if spec.period is not None:
        parts.append(
            f"PÉRIODE {spec.period.granularity.upper()} {spec.period.value}"
        )
    if spec.group_by is not None:
        parts.append(f"GROUP BY {spec.group_by}")
    return " · ".join(parts)


def _filter_text(value: Any) -> str:
    if isinstance(value, list):
        return "(" + ", ".join(str(item) for item in value) + ")"
    return str(value)


def _naive(value: datetime) -> datetime:
    return value.replace(tzinfo=None) if value.tzinfo is not None else value


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _to_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    for token in ("€", "$", "£", "%", "EUR", "USD"):
        text = text.replace(token, "")
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif text.count(",") == 1:
        text = text.replace(",", ".")
    elif "," in text:
        text = text.replace(",", "")
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return -number if negative else number


def _parse_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, int | float):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _period_key(value: date, granularity: str) -> str:
    if granularity == "year":
        return f"{value.year:04d}"
    if granularity == "quarter":
        quarter = (value.month - 1) // 3 + 1
        return f"{value.year:04d}-Q{quarter}"
    return f"{value.year:04d}-{value.month:02d}"


def _previous_period_key(key: str, granularity: str) -> str:
    if granularity == "year":
        return f"{int(key) - 1:04d}"
    if granularity == "quarter":
        year_text, quarter_text = key.split("-Q")
        year = int(year_text)
        quarter = int(quarter_text) - 1
        if quarter == 0:
            year -= 1
            quarter = 4
        return f"{year:04d}-Q{quarter}"
    year_text, month_text = key.split("-")
    year = int(year_text)
    month = int(month_text) - 1
    if month == 0:
        year -= 1
        month = 12
    return f"{year:04d}-{month:02d}"


def _jsonable(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(item) for item in value]
    return value


__all__ = [
    "GENERATOR",
    "compute_kpi",
    "create_dashboard",
    "create_dataset",
    "create_kpi",
    "dashboard_detail",
    "dashboard_export",
    "dashboard_export_csv",
    "dashboard_summary",
    "dataset_csv",
    "dataset_csv_name",
    "dataset_out",
    "delete_dashboard",
    "delete_dataset",
    "delete_kpi",
    "get_dashboard",
    "get_dataset",
    "get_kpi",
    "kpi_out",
    "list_dashboards",
    "update_kpi",
]
