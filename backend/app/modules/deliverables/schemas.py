import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TemplateSectionOut(BaseModel):
    key: str
    heading: str
    kind: str


class TemplateOut(BaseModel):
    key: str
    name: str
    description: str
    version: str
    formats: list[str]
    requires_approval: bool
    sections: list[TemplateSectionOut]


class DeliverableCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    template_key: str = Field(min_length=2, max_length=64)
    format: str = Field(min_length=2, max_length=8)
    instruction: str | None = Field(default=None, max_length=4000)
    document_ids: list[uuid.UUID] = Field(min_length=1)


class DeliverableRegenerate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    format: str | None = Field(default=None, min_length=2, max_length=8)
    instruction: str | None = Field(default=None, max_length=4000)
    section_keys: list[str] | None = None
    edits: dict[str, str] | None = None


class DeliverableSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    position: int
    document_id: uuid.UUID | None
    chunk_id: uuid.UUID | None
    document_title: str
    version_number: int
    locator: str | None
    page_number: int | None
    sheet_name: str | None
    snippet: str
    score: float


class DeliverableVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_number: int
    format: str
    status: str
    size_bytes: int
    checksum: str
    generator: str
    provider: str
    model: str
    parameters: dict[str, Any]
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    created_at: datetime


class DeliverableSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    template_key: str
    template_version: str
    format: str
    status: str
    current_version: int
    source_document_ids: list[str]
    instruction: str | None
    created_at: datetime
    updated_at: datetime


class DeliverableDetail(DeliverableSummary):
    versions: list[DeliverableVersionOut]


class DeliverablePreview(BaseModel):
    deliverable_id: uuid.UUID
    title: str
    template_key: str
    template_version: str
    format: str
    version_number: int
    version_status: str
    spec: dict[str, Any]
