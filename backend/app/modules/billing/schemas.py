import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PlanFeatureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    label: str
    limit_value: int | None
    unit: str | None
    sort_order: int


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    price_monthly: float
    currency: str
    features: list[PlanFeatureOut]


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    started_at: datetime
    current_period_end: datetime | None
    plan: PlanOut
    plan_snapshot: dict | None = None
    payment_reference: str | None = None
    payment_status: str | None = None
    checkout_url: str | None = None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference: str
    provider: str
    kind: str
    status: str
    provider_reference: str | None = None
    amount_cents: int
    currency: str
    plan_code: str | None = None
    pack_code: str | None = None
    credits: int | None = None
    checkout_url: str | None = None
    paid_at: datetime | None = None
    created_at: datetime


class UsageFeatureOut(BaseModel):
    key: str
    label: str
    limit: int | None
    used: int
    remaining: int | None
    unit: str | None


class CreditBalanceOut(BaseModel):
    balance: int
    monthly_balance: int = 0
    pack_balance: int = 0
    period_start: datetime | None = None


class CreditPackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    credits: int
    price_eur: float
    currency: str


class PackPurchaseOut(BaseModel):
    pack: CreditPackOut
    credits_added: int
    payment_reference: str
    status: str
    checkout_url: str | None = None
    balance: int
    monthly_balance: int
    pack_balance: int


class UsageSummaryOut(BaseModel):
    plan: PlanOut
    period: str
    features: list[UsageFeatureOut]
    over_quota: bool = False
    over_quota_features: list[str] = Field(default_factory=list)
    credits: CreditBalanceOut


class PlanChangeRequest(BaseModel):
    plan_code: str


class CreditConsumeRequest(BaseModel):
    amount: int = Field(gt=0)
    reason: str = Field(min_length=1, max_length=255)


class CreditTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount: int
    reason: str
    created_by: uuid.UUID | None
    created_at: datetime
    kind: str = "manual_consume"
    cost_eur: float = 0.0
    balance_after: int | None = None
    reference: str | None = None
    meta: dict | None = None
