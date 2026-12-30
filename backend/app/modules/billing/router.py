from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.deps import OrgContext, get_org_context, require_permission
from app.core.errors import NotFoundError
from app.core.permissions import Permission
from app.db.session import get_db
from app.modules.billing import credits as credits_service
from app.modules.billing import payments, service
from app.modules.billing.payment_provider import get_payment_provider
from app.modules.billing.schemas import (
    CreditBalanceOut,
    CreditConsumeRequest,
    CreditPackOut,
    CreditTransactionOut,
    PackPurchaseOut,
    PaymentOut,
    PlanChangeRequest,
    PlanOut,
    SubscriptionOut,
    UsageSummaryOut,
)

public_router = APIRouter()
router = APIRouter()


@public_router.get("/credits/packs", response_model=list[CreditPackOut])
def list_credit_packs(
    db: Annotated[Session, Depends(get_db)],
) -> list[CreditPackOut]:
    return [
        CreditPackOut.model_validate(pack)
        for pack in credits_service.list_credit_packs(db)
    ]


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
    return SubscriptionOut.model_validate(service.subscription_out(subscription))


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
        user_id=ctx.user.id,
    )
    return SubscriptionOut.model_validate(service.subscription_out(subscription))


@public_router.post("/webhooks/{provider}")
async def payment_webhook(
    provider: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    payments.process_webhook(
        db,
        provider=provider,
        payload=payload,
        signature=signature,
    )
    db.commit()
    return {"status": "ok"}


@router.get("/payments/{reference}", response_model=PaymentOut)
@router.get("/payments/{reference}/status", response_model=PaymentOut)
def payment_status(
    reference: str,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_READ))],
) -> PaymentOut:
    payment = payments.get_payment(
        ctx.db,
        organization_id=ctx.organization.id,
        reference=reference,
    )
    return PaymentOut.model_validate(payment)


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


@router.post("/credits/packs/{pack_code}/purchase", response_model=PackPurchaseOut)
def purchase_credit_pack(
    pack_code: str,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_MANAGE))],
) -> PackPurchaseOut:
    result = service.purchase_credit_pack(
        ctx.db,
        organization_id=ctx.organization.id,
        pack_code=pack_code,
        user_id=ctx.user.id,
    )
    return PackPurchaseOut.model_validate(result)
