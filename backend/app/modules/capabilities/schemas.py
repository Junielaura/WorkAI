import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

FiniteFloat = Annotated[float, Field(allow_inf_nan=False)]


class SeriesRequest(BaseModel):
    values: list[FiniteFloat] = Field(min_length=2, max_length=500)
    horizon: int = Field(default=3, ge=1, le=24)


class PublicSandboxRequest(BaseModel):
    values: list[FiniteFloat] = Field(min_length=1, max_length=100)


class PredictionOut(BaseModel):
    id: uuid.UUID | None = None
    values: list[float] = Field(default_factory=list)
    horizon: int = 3
    forecast: list[float]
    slope: float
    intercept: float
    r2: float
    trend: Literal["up", "down", "flat"]
    anomaly_indices: list[int] = Field(default_factory=list)
    created_at: datetime | None = None


class PredictionList(BaseModel):
    items: list[PredictionOut]
    total: int


class SandboxOut(BaseModel):
    count: int
    sum: float
    mean: float
    median: float
    min: float
    max: float
    std_dev: float
    anomaly_indices: list[int]


class KnowledgeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list, max_length=20)
    status: Literal["draft", "published"] = "draft"


class KnowledgeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    body: str | None = Field(default=None, min_length=1)
    tags: list[str] | None = Field(default=None, max_length=20)
    status: Literal["draft", "published"] | None = None


class KnowledgeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    body: str
    tags: list[str]
    status: str
    created_by: uuid.UUID
    updated_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class KnowledgeList(BaseModel):
    items: list[KnowledgeOut]
    total: int


class ConnectorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    kind: Literal["webhook", "http", "csv", "manual"]
    config: dict[str, Any] = Field(default_factory=dict)


class ConnectorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    config: dict[str, Any] | None = None
    status: Literal["active", "disabled"] | None = None


class ConnectorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: str
    config: dict[str, Any]
    status: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ConnectorTestOut(BaseModel):
    ok: bool
    result: dict[str, Any] | None = None
    error: str | None = None


class MarketplaceItem(BaseModel):
    id: str
    name: str
    description: str
    category: str
    steps: list[dict[str, Any]]


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    resource_type: str
    resource_id: str | None
    result: str
    meta: dict[str, Any]
    created_at: datetime


class ActivityList(BaseModel):
    items: list[ActivityOut]
    total: int
