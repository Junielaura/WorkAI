import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.billing.schemas import PlanOut, SubscriptionOut


class AdminPlanFeatureIn(BaseModel):
    key: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    label: str = Field(min_length=1, max_length=160)
    limit_value: int | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=32)
    sort_order: int = Field(default=0, ge=0)


def _unique_feature_keys(features: list[AdminPlanFeatureIn]) -> list[AdminPlanFeatureIn]:
    keys = [feature.key for feature in features]
    if len(keys) != len(set(keys)):
        raise ValueError("Feature keys must be unique")
    return features


class AdminPlanCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    price_monthly: float = Field(default=0.0, ge=0)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    is_public: bool = True
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0)
    features: list[AdminPlanFeatureIn] = Field(default_factory=list)

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str) -> str:
        return value.upper()

    @field_validator("features")
    @classmethod
    def _features(cls, value: list[AdminPlanFeatureIn]) -> list[AdminPlanFeatureIn]:
        return _unique_feature_keys(value)


class AdminPlanUpdate(BaseModel):
    code: str | None = Field(
        default=None, min_length=2, max_length=32, pattern=r"^[a-z0-9][a-z0-9_-]*$"
    )
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    price_monthly: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_public: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0)
    features: list[AdminPlanFeatureIn] | None = None

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else value

    @field_validator("features")
    @classmethod
    def _features(
        cls, value: list[AdminPlanFeatureIn] | None
    ) -> list[AdminPlanFeatureIn] | None:
        return _unique_feature_keys(value) if value is not None else value

    @model_validator(mode="after")
    def _non_nullable_fields(self) -> "AdminPlanUpdate":
        non_nullable = {
            "code",
            "name",
            "price_monthly",
            "currency",
            "is_public",
            "is_active",
            "sort_order",
            "features",
        }
        for field in non_nullable & self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class AdminPlanOut(PlanOut):
    is_public: bool
    is_active: bool
    sort_order: int
    is_customized: bool = False
    subscriber_count: int = 0
    created_at: datetime
    updated_at: datetime


class AdminSubscriptionOut(SubscriptionOut):
    pass


class PlanAssignRequest(BaseModel):
    plan_code: str = Field(min_length=1, max_length=32)


class AuditLogOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID | None
    actor_id: uuid.UUID | None
    actor_email: str | None = None
    actor_name: str | None = None
    action: str
    resource_type: str
    resource_id: str | None
    result: str
    meta: dict[str, Any]
    created_at: datetime


class AuditLogList(BaseModel):
    items: list[AuditLogOut]
    total: int


class AdminInvoiceOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    payment_id: uuid.UUID
    provider: str
    number: str
    provider_invoice_id: str | None
    status: str
    amount_cents: int
    currency: str
    description: str | None
    issued_at: datetime
    paid_at: datetime
    meta: dict[str, Any] | None = None
    created_at: datetime
    payment_reference: str | None = None
    payment_kind: str | None = None
    payment_status: str | None = None
    plan_code: str | None = None
    pack_code: str | None = None


class AdminInvoiceList(BaseModel):
    items: list[AdminInvoiceOut]
    total: int
