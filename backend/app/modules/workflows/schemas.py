import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

StepType = Literal["create_task", "notification", "noop"]


class WorkflowStep(BaseModel):
    type: StepType
    config: dict[str, Any] = Field(default_factory=dict)


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    trigger_type: Literal["manual", "schedule"] = "manual"
    steps: list[WorkflowStep] = Field(min_length=1, max_length=50)


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    trigger_type: Literal["manual", "schedule"] | None = None
    steps: list[WorkflowStep] | None = Field(default=None, min_length=1, max_length=50)


class WorkflowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    description: str | None
    status: str
    version: int
    trigger_type: str
    steps: list[dict[str, Any]]
    created_by: uuid.UUID
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ValidationOut(BaseModel):
    valid: bool
    errors: list[str]


class SimulationOut(BaseModel):
    actions: list[dict[str, Any]]


class WorkflowRunCreate(BaseModel):
    idempotency_key: str | None = Field(default=None, max_length=128)
    input: dict[str, Any] = Field(default_factory=dict)


class WorkflowRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_id: uuid.UUID
    status: str
    trigger: str
    input_payload: dict[str, Any]
    output_payload: dict[str, Any]
    error_message: str | None
    idempotency_key: str | None
    started_at: datetime
    finished_at: datetime | None
    created_at: datetime
