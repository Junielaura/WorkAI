import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Aggregation = Literal["sum", "avg", "min", "max", "count", "count_distinct"]
FilterOperator = Literal["eq", "neq", "gt", "gte", "lt", "lte", "contains", "in"]
Granularity = Literal["year", "quarter", "month"]


class DashboardCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)


class DashboardSummary(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    dataset_count: int
    kpi_count: int
    created_at: datetime
    updated_at: datetime


class DatasetCreate(BaseModel):
    document_id: uuid.UUID
    sheet_name: str | None = Field(default=None, max_length=255)


class ColumnProfile(BaseModel):
    key: str
    kind: str
    missing: int
    non_missing: int


class DatasetOut(BaseModel):
    id: uuid.UUID
    dashboard_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    extension: str
    version_number: int
    sheet_name: str | None
    row_count: int
    column_count: int
    missing_total: int
    columns: list[ColumnProfile]
    preview_rows: list[list[Any]]
    status: str
    computed_at: datetime
    created_at: datetime
    updated_at: datetime


class KpiFilter(BaseModel):
    column: str = Field(min_length=1, max_length=255)
    operator: FilterOperator
    value: Any


class KpiPeriod(BaseModel):
    column: str = Field(min_length=1, max_length=255)
    granularity: Granularity
    value: str = Field(min_length=4, max_length=16)
    compare_previous: bool = False


class KpiSpec(BaseModel):
    aggregation: Aggregation
    column: str = Field(min_length=1, max_length=255)
    filters: list[KpiFilter] = Field(default_factory=list, max_length=10)
    period: KpiPeriod | None = None
    group_by: str | None = Field(default=None, max_length=255)


class KpiCreate(BaseModel):
    dataset_id: uuid.UUID
    name: str = Field(min_length=1, max_length=255)
    definition: str = Field(min_length=1, max_length=4000)
    unit: str = Field(default="", max_length=32)
    period_label: str | None = Field(default=None, max_length=128)
    spec: KpiSpec


class KpiUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    definition: str | None = Field(default=None, min_length=1, max_length=4000)
    unit: str | None = Field(default=None, max_length=32)
    period_label: str | None = Field(default=None, max_length=128)
    spec: KpiSpec | None = None


class KpiSeriesPoint(BaseModel):
    label: str
    value: float


class KpiOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dashboard_id: uuid.UUID
    dataset_id: uuid.UUID
    name: str
    definition: str
    unit: str
    period: str
    formula: str
    spec: dict[str, Any]
    value: float | None
    previous_value: float | None
    delta: float | None
    delta_pct: float | None
    series: list[KpiSeriesPoint]
    row_count: int
    status: str
    computed_at: datetime | None
    source_document_id: uuid.UUID
    source_document_title: str
    created_at: datetime
    updated_at: datetime


class DashboardDetail(DashboardSummary):
    datasets: list[DatasetOut]
    kpis: list[KpiOut]
