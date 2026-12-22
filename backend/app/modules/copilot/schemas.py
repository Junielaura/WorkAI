import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MissionCreate(BaseModel):
    objective: str = Field(min_length=3, max_length=4000)
    document_ids: list[uuid.UUID] | None = None


class MissionStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    step_index: int
    agent: str
    title: str
    status: str
    output_text: str | None
    provider: str | None
    model: str | None
    prompt_tokens: int
    completion_tokens: int
    cost_estimate: float
    latency_ms: int
    requires_approval: bool
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    created_at: datetime


class MissionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    objective: str
    status: str
    document_ids: list[str] | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class MissionDetail(MissionSummary):
    steps: list[MissionStepOut]
