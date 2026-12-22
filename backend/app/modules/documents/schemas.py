import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DocumentType = Literal[
    "report", "invoice", "data_table", "meeting_notes", "administrative", "other"
]


class CollectionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class CollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime


class DocumentVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_number: int
    size_bytes: int
    mime_type: str
    checksum: str
    status: str
    processed_at: datetime | None
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    collection_id: uuid.UUID | None
    title: str
    source_filename: str
    mime_type: str
    extension: str
    size_bytes: int
    checksum: str
    status: str
    document_type: str
    classification_confidence: float
    classified_at: datetime | None
    embedding_status: str
    chunk_count: int
    error_message: str | None
    processed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DocumentClassificationUpdate(BaseModel):
    document_type: DocumentType


class DocumentListResponse(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_id: uuid.UUID
    chunk_index: int
    content: str
    page_number: int | None
    sheet_name: str | None
    locator: str | None
    token_count: int | None


class ChunkListResponse(BaseModel):
    items: list[ChunkOut]
    total: int
    limit: int
    offset: int


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=50)
    document_id: uuid.UUID | None = None


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    version_number: int
    content: str
    page_number: int | None
    sheet_name: str | None
    locator: str | None
    score: float


class SearchResponse(BaseModel):
    query: str
    mode: str
    results: list[SearchResult]
