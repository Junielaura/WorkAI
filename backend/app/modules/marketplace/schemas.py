import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip_required(value: str) -> str:
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("Value must not be blank")
    return trimmed


class MarketplaceListingCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=4000)
    category: str = Field(min_length=1, max_length=100)
    steps: list[dict[str, Any]] = Field(default_factory=list, max_length=50)

    @field_validator("name", "description", "category", mode="before")
    @classmethod
    def strip_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("name", "description", "category")
    @classmethod
    def reject_blank_strings(cls, value: str) -> str:
        return _strip_required(value)


class MarketplaceListingUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    steps: list[dict[str, Any]] | None = Field(default=None, max_length=50)

    @field_validator("name", "description", "category", "steps", mode="before")
    @classmethod
    def reject_explicit_nulls(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("Field cannot be null")
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("name", "description", "category")
    @classmethod
    def reject_blank_strings(cls, value: str) -> str:
        return _strip_required(value)


class MarketplaceListingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    created_by: uuid.UUID
    updated_by: uuid.UUID
    name: str
    description: str
    category: str
    steps: list[dict[str, Any]]
    status: str
    version: int
    rejection_reason: str | None
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    submitted_at: datetime | None
    published_at: datetime | None
    previous_version_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class MarketplaceInstallationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    listing_id: uuid.UUID
    workflow_id: uuid.UUID
    installed_by: uuid.UUID
    created_at: datetime


class MarketplaceRejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value
