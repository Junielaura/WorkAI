import uuid
from datetime import date, datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.config import settings

Frequency = Literal["daily", "weekly", "monthly"]


def _validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Fuseau horaire invalide") from exc
    return value


class ReportCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    frequency: Frequency = "monthly"
    timezone: str = Field(default="Europe/Paris", min_length=1, max_length=64)
    document_ids: list[uuid.UUID] = Field(
        default_factory=list, max_length=settings.REPORT_MAX_SOURCES
    )
    dashboard_id: uuid.UUID | None = None
    compare_previous: bool = True
    schedule_enabled: bool = True

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, value: str) -> str:
        return _validate_timezone(value)

    @model_validator(mode="after")
    def _require_source(self) -> "ReportCreate":
        if not self.document_ids and self.dashboard_id is None:
            raise ValueError("Sélectionnez au moins un document ou un dashboard.")
        return self


class ReportUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    frequency: Frequency | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    document_ids: list[uuid.UUID] | None = Field(
        default=None, max_length=settings.REPORT_MAX_SOURCES
    )
    dashboard_id: uuid.UUID | None = None
    compare_previous: bool | None = None
    schedule_enabled: bool | None = None

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, value: str | None) -> str | None:
        return _validate_timezone(value) if value is not None else None


class ReportRunRequest(BaseModel):
    period_start: date | None = None
    period_end: date | None = None

    @model_validator(mode="after")
    def _both_or_none(self) -> "ReportRunRequest":
        if (self.period_start is None) != (self.period_end is None):
            raise ValueError("Indiquez une date de début et une date de fin.")
        return self


class LifecycleAction(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


class ReportRunSummary(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    run_number: int
    attempt: int
    period_start: date
    period_end: date
    status: str
    checks: dict[str, Any]
    generator: str
    generated_at: datetime | None
    error_message: str | None
    comment: str | None
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    rejected_by: uuid.UUID | None
    rejected_at: datetime | None
    published_by: uuid.UUID | None
    published_at: datetime | None
    archived_at: datetime | None
    created_at: datetime


class ReportRunOut(ReportRunSummary):
    content: dict[str, Any]


class ReportSummary(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: str
    frequency: str
    timezone: str
    document_ids: list[uuid.UUID]
    dashboard_id: uuid.UUID | None
    compare_previous: bool
    schedule_enabled: bool
    next_run_at: datetime | None
    last_run_at: datetime | None
    latest_run: ReportRunSummary | None
    created_at: datetime
    updated_at: datetime


class ReportDetail(ReportSummary):
    runs: list[ReportRunSummary]
