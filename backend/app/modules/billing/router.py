from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import OrgContext, get_org_context, require_permission
from app.core.errors import NotFoundError
from app.core.permissions import Permission
from app.db.session import get_db
from app.modules.billing import service
from app.modules.billing.payment_provider import get_payment_provider
from app.modules.billing.schemas import (
    CreditBalanceOut,
    CreditConsumeRequest,
    CreditTransactionOut,
    PlanChangeRequest,
    PlanOut,
    SubscriptionOut,
    UsageSummaryOut,
)

public_router = APIRouter()
router = APIRouter()


@public_router.get("/public", response_model=list[PlanOut])
def list_public_plans(db: Annotated[Session, Depends(get_db)]) -> list[PlanOut]:
    return [
        PlanOut.model_validate(plan) for plan in service.list_public_plans(db)
    ]


@router.get("/subscription", response_model=SubscriptionOut)
def current_subscription(
    ctx: Annotated[OrgContext, Depends(get_org_context)],
) -> SubscriptionOut:
    subscription = service.get_subscription(ctx.db, ctx.organization.id)
    if subscription is None:
        raise NotFoundError("No subscription for this organization")
    return SubscriptionOut.model_validate(subscription)


@router.get("/usage", response_model=UsageSummaryOut)
def usage(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_READ))],
) -> UsageSummaryOut:
    return UsageSummaryOut.model_validate(
        service.usage_summary(ctx.db, organization_id=ctx.organization.id)
    )


@router.post("/change-plan", response_model=SubscriptionOut)
def change_plan(
    payload: PlanChangeRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_MANAGE))],
) -> SubscriptionOut:
    subscription = service.change_plan(
        ctx.db,
        organization_id=ctx.organization.id,
        plan_code=payload.plan_code,
    )
    return SubscriptionOut.model_validate(subscription)


@router.post("/credits/consume", response_model=CreditBalanceOut)
def consume_credits(
    payload: CreditConsumeRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_MANAGE))],
) -> CreditBalanceOut:
    wallet = service.consume_credits(
        ctx.db,
        organization_id=ctx.organization.id,
        amount=payload.amount,
        reason=payload.reason,
        user_id=ctx.user.id,
    )
    return CreditBalanceOut(balance=wallet.balance)


@router.get("/credits/transactions", response_model=list[CreditTransactionOut])
def credit_transactions(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_READ))],
) -> list[CreditTransactionOut]:
    return [
        CreditTransactionOut.model_validate(item)
        for item in service.list_credit_transactions(
            ctx.db, organization_id=ctx.organization.id
        )
    ]


@router.get("/payment-provider", response_model=dict[str, str])
def payment_provider_status(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_READ))],
) -> dict[str, str]:
    provider = get_payment_provider()
    name = provider.__class__.__name__
    return {"provider": name}
