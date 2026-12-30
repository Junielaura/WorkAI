from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.modules.audit import service as audit_service
from app.modules.billing import credits as credits_service
from app.modules.billing.models import (
    Invoice,
    Payment,
    PaymentWebhookEvent,
    Subscription,
)
from app.modules.billing.payment_provider import get_payment_provider

PAID_EVENT_TYPES = {
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
}
FAILED_EVENT_TYPES = {
    "checkout.session.async_payment_failed",
    "payment_intent.payment_failed",
}
CANCELLED_EVENT_TYPES = {"checkout.session.expired"}


def _provider_name() -> str:
    settings = get_settings()
    return str(getattr(settings, "BILLING_PROVIDER", "") or "").strip().lower()


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "items"):
        return dict(value.items())
    to_dict = getattr(value, "to_dict_recursive", None)
    if callable(to_dict):
        return dict(to_dict())
    return {}


def _amount_cents(price_eur: float) -> int:
    return int(round(float(price_eur) * 100))


def _payment_reference() -> str:
    return f"pay_{uuid.uuid4().hex}"


def _invoice_number() -> str:
    return f"INV-{datetime.now(UTC).strftime('%Y%m%d')}-{uuid.uuid4().hex[:10].upper()}"


def _apply_plan(subscription: Subscription, plan: Any, db: Session) -> None:
    from app.modules.billing import service as billing_service

    billing_service.apply_plan(db, subscription, plan)


def _create_invoice(
    db: Session,
    *,
    payment: Payment,
    provider_invoice_id: str | None = None,
    description: str,
    now: datetime,
) -> Invoice | None:
    existing = db.execute(
        select(Invoice).where(Invoice.payment_id == payment.id)
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    invoice = Invoice(
        organization_id=payment.organization_id,
        payment_id=payment.id,
        provider=payment.provider,
        number=_invoice_number(),
        provider_invoice_id=provider_invoice_id,
        status="paid",
        amount_cents=payment.amount_cents,
        currency=payment.currency,
        description=description,
        issued_at=now,
        paid_at=now,
        meta={"payment_reference": payment.reference},
    )
    db.add(invoice)
    db.flush()
    return invoice


def confirm_payment(
    db: Session,
    *,
    payment: Payment,
    provider_reference: str | None = None,
    provider_invoice_id: str | None = None,
    provider_customer_id: str | None = None,
    provider_subscription_id: str | None = None,
) -> bool:
    if payment.status == "paid":
        return False
    if payment.status in {"cancelled", "failed"}:
        raise AppError("Ce paiement est déjà clôturé.")
    if provider_reference:
        payment.provider_reference = provider_reference

    now = datetime.now(UTC)
    if payment.kind == "credit_pack":
        if not payment.pack_code:
            raise AppError("Pack de crédits manquant pour ce paiement.")
        pack = credits_service.get_credit_pack(db, payment.pack_code)
        credits_service.credit_pack_purchase(
            db,
            organization_id=payment.organization_id,
            pack_code=pack.code,
            payment_reference=payment.reference,
            user_id=payment.user_id,
        )
        description = f"Pack de crédits {pack.name}"
    elif payment.kind == "plan_change":
        from app.modules.billing import service as billing_service

        if not payment.plan_code:
            raise AppError("Offre manquante pour ce paiement.")
        plan = billing_service.get_plan_by_code(db, payment.plan_code)
        if plan is None or not plan.is_active:
            raise AppError("Offre inconnue ou inactive.")
        subscription = billing_service.get_subscription(
            db, payment.organization_id
        )
        if subscription is None:
            raise AppError("Aucun abonnement à modifier.")
        _apply_plan(subscription, plan, db)
        if provider_customer_id:
            subscription.provider_customer_id = provider_customer_id
        if provider_subscription_id:
            subscription.provider_subscription_id = provider_subscription_id
        description = f"Abonnement {plan.name}"
    else:
        raise AppError("Type de paiement inconnu.")

    payment.status = "paid"
    payment.paid_at = now
    db.flush()
    _create_invoice(
        db,
        payment=payment,
        provider_invoice_id=provider_invoice_id,
        description=description,
        now=now,
    )
    audit_service.record(
        db,
        action="billing.payment.confirmed",
        resource_type="payment",
        result="success",
        organization_id=payment.organization_id,
        actor_id=payment.user_id,
        resource_id=payment.reference,
        meta={
            "kind": payment.kind,
            "provider": payment.provider,
            "amount_cents": payment.amount_cents,
            "currency": payment.currency,
        },
    )
    db.flush()
    return True


def purchase_credit_pack(
    db: Session,
    *,
    organization_id: uuid.UUID,
    pack_code: str,
    user_id: uuid.UUID | None = None,
) -> dict:
    from app.modules.billing import service as billing_service

    pack = credits_service.get_credit_pack(db, pack_code)
    provider = get_payment_provider()
    provider_name = _provider_name()
    reference = _payment_reference()
    payment = Payment(
        organization_id=organization_id,
        provider=provider_name,
        kind="credit_pack",
        status="pending",
        reference=reference,
        amount_cents=_amount_cents(pack.price_eur),
        currency=pack.currency.upper(),
        pack_code=pack.code,
        credits=pack.credits,
        user_id=user_id,
        meta={"pack_name": pack.name},
    )
    db.add(payment)
    db.flush()

    result = provider.create_pack_payment(
        organization_id=str(organization_id),
        pack_code=pack.code,
        pack_name=pack.name,
        credits=pack.credits,
        price_eur=pack.price_eur,
        currency=pack.currency,
        user_id=str(user_id) if user_id else None,
        payment_reference=reference,
    )
    status = str(result.get("status", "pending")).strip().lower()
    provider_reference = str(
        result.get("id") or result.get("payment_reference") or ""
    ).strip()
    payment.provider_reference = provider_reference or None
    payment.checkout_url = (
        str(result["checkout_url"]) if result.get("checkout_url") else None
    )
    payment.meta = {
        "pack_name": pack.name,
        "provider_status": status,
    }
    db.flush()

    credits_added = 0
    if status == "paid":
        confirm_payment(
            db,
            payment=payment,
            provider_reference=provider_reference or None,
            provider_invoice_id=(
                str(result["invoice_id"]) if result.get("invoice_id") else None
            ),
        )
        credits_added = pack.credits

    wallet = billing_service.get_or_create_wallet(
        db, organization_id=organization_id
    )
    return {
        "pack": pack,
        "credits_added": credits_added,
        "payment_reference": payment.reference,
        "status": payment.status,
        "checkout_url": payment.checkout_url,
        "balance": wallet.balance,
        "monthly_balance": wallet.monthly_balance,
        "pack_balance": wallet.pack_balance,
    }


def change_plan(
    db: Session,
    *,
    organization_id: uuid.UUID,
    plan_code: str,
    user_id: uuid.UUID | None = None,
) -> Subscription:
    from app.modules.billing import service as billing_service

    subscription = billing_service.get_subscription(db, organization_id)
    if subscription is None:
        raise AppError("Aucun abonnement à modifier.")
    plan = billing_service.get_plan_by_code(db, plan_code)
    if plan is None or not plan.is_active:
        raise AppError("Offre inconnue ou inactive.")

    provider = get_payment_provider()
    provider_name = _provider_name()
    reference = _payment_reference()
    payment = Payment(
        organization_id=organization_id,
        provider=provider_name,
        kind="plan_change",
        status="pending",
        reference=reference,
        amount_cents=_amount_cents(plan.price_monthly),
        currency=plan.currency.upper(),
        plan_id=plan.id,
        plan_code=plan.code,
        user_id=user_id,
        meta={"plan_name": plan.name},
    )
    db.add(payment)
    db.flush()

    result = provider.change_plan(
        organization_id=str(organization_id),
        plan_code=plan.code,
        plan_name=plan.name,
        price_eur=plan.price_monthly,
        currency=plan.currency,
        user_id=str(payment.user_id) if payment.user_id else None,
        payment_reference=reference,
        customer_id=subscription.provider_customer_id,
        provider_subscription_id=subscription.provider_subscription_id,
    )
    status = str(result.get("status", "pending")).strip().lower()
    provider_reference = str(
        result.get("id") or result.get("payment_reference") or ""
    ).strip()
    payment.provider_reference = provider_reference or None
    payment.checkout_url = (
        str(result["checkout_url"]) if result.get("checkout_url") else None
    )
    payment.meta = {
        "plan_name": plan.name,
        "provider_status": status,
    }
    db.flush()

    if status == "paid":
        confirm_payment(
            db,
            payment=payment,
            provider_reference=provider_reference or None,
            provider_customer_id=(
                str(result["customer_id"]) if result.get("customer_id") else None
            ),
            provider_subscription_id=(
                str(result["subscription_id"])
                if result.get("subscription_id")
                else None
            ),
        )

    subscription.payment_reference = payment.reference  # type: ignore[attr-defined]
    subscription.payment_status = payment.status  # type: ignore[attr-defined]
    subscription.checkout_url = payment.checkout_url  # type: ignore[attr-defined]
    return subscription


def get_payment(
    db: Session, *, organization_id: uuid.UUID, reference: str
) -> Payment:
    filters = [
        Payment.reference == reference,
        Payment.provider_reference == reference,
    ]
    try:
        filters.append(Payment.id == uuid.UUID(reference))
    except ValueError:
        pass
    payment = db.execute(
        select(Payment).where(
            Payment.organization_id == organization_id,
            or_(*filters),
        )
    ).scalars().first()
    if payment is None:
        raise NotFoundError("Paiement introuvable.")
    return payment


def _find_payment_for_event(
    db: Session, *, provider: str, reference: str
) -> Payment:
    payment = db.execute(
        select(Payment).where(
            Payment.provider == provider,
            Payment.reference == reference,
        )
    ).scalar_one_or_none()
    if payment is None:
        payment = db.execute(
            select(Payment).where(
                Payment.provider == provider,
                Payment.provider_reference == reference,
            )
        ).scalars().first()
    if payment is None:
        raise AppError("Paiement introuvable pour cet événement.")
    return payment


def _event_reference(meta: dict[str, Any], obj: dict[str, Any]) -> str:
    reference = (
        meta.get("payment_reference")
        or obj.get("client_reference_id")
        or obj.get("id")
    )
    if not reference:
        raise AppError("Référence de paiement absente de l'événement.")
    return str(reference)


def _validate_paid_event(
    payment: Payment, meta: dict[str, Any], obj: dict[str, Any]
) -> None:
    organization_id = meta.get("organization_id")
    if not organization_id or str(organization_id) != str(payment.organization_id):
        raise AppError("Organisation incohérente pour ce paiement.")

    raw_amount = obj.get("amount_total", obj.get("amount_paid"))
    if raw_amount is None:
        raise AppError("Montant absent de l'événement.")
    try:
        amount_cents = int(raw_amount)
    except (TypeError, ValueError) as exc:
        raise AppError("Montant de paiement invalide.") from exc
    if amount_cents != payment.amount_cents:
        raise AppError("Montant de paiement incohérent.")

    currency = str(obj.get("currency") or "").strip().upper()
    if not currency or currency != payment.currency.upper():
        raise AppError("Devise de paiement incohérente.")

    if payment.kind == "credit_pack":
        if str(meta.get("pack_code") or "") != str(payment.pack_code or ""):
            raise AppError("Pack de crédits incohérent pour ce paiement.")
    elif payment.kind == "plan_change":
        if str(meta.get("plan_code") or "") != str(payment.plan_code or ""):
            raise AppError("Offre incohérente pour ce paiement.")
    else:
        raise AppError("Type de paiement inconnu.")


def _record_event(
    db: Session,
    *,
    provider: str,
    event: dict[str, Any],
    organization_id: uuid.UUID | None,
    status: str = "processed",
) -> PaymentWebhookEvent:
    entry = PaymentWebhookEvent(
        provider=provider,
        event_id=str(event["id"]),
        event_type=str(event.get("type") or ""),
        organization_id=organization_id,
        status=status,
        payload=event,
        processed_at=datetime.now(UTC),
    )
    db.add(entry)
    db.flush()
    return entry


def process_webhook(
    db: Session,
    *,
    provider: str,
    payload: bytes,
    signature: str | None,
) -> PaymentWebhookEvent | None:
    provider = provider.strip().lower()
    if provider != "stripe":
        raise AppError(f"Fournisseur de webhook inconnu : « {provider} ».")
    from app.modules.billing.payment_provider import StripeProvider

    event = StripeProvider().verify_webhook(payload, signature)
    event_id = event.get("id")
    if not event_id:
        raise AppError("Événement webhook sans identifiant.")

    existing = db.execute(
        select(PaymentWebhookEvent).where(
            PaymentWebhookEvent.provider == provider,
            PaymentWebhookEvent.event_id == str(event_id),
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    event_type = str(event.get("type") or "")
    data = _as_dict(event.get("data"))
    obj = _as_dict(data.get("object"))
    meta = _as_dict(obj.get("metadata"))
    organization_id: uuid.UUID | None = None

    if event_type in PAID_EVENT_TYPES:
        if (
            event_type == "checkout.session.completed"
            and str(obj.get("payment_status") or "paid").strip().lower()
            != "paid"
        ):
            return _record_event(
                db,
                provider=provider,
                event=event,
                organization_id=None,
                status="ignored",
            )
        reference = _event_reference(meta, obj)
        payment = _find_payment_for_event(
            db, provider=provider, reference=reference
        )
        _validate_paid_event(payment, meta, obj)
        organization_id = payment.organization_id
        if payment.status == "paid":
            return _record_event(
                db,
                provider=provider,
                event=event,
                organization_id=organization_id,
                status="duplicate",
            )
        provider_reference = str(obj.get("id") or "").strip() or None
        raw_invoice = obj.get("invoice")
        provider_invoice_id = (
            str(raw_invoice) if raw_invoice else None
        )
        raw_customer = obj.get("customer")
        raw_subscription = obj.get("subscription")
        confirm_payment(
            db,
            payment=payment,
            provider_reference=provider_reference,
            provider_invoice_id=provider_invoice_id,
            provider_customer_id=(
                str(raw_customer) if raw_customer else None
            ),
            provider_subscription_id=(
                str(raw_subscription) if raw_subscription else None
            ),
        )
        return _record_event(
            db,
            provider=provider,
            event=event,
            organization_id=organization_id,
            status="processed",
        )

    if event_type in CANCELLED_EVENT_TYPES or event_type in FAILED_EVENT_TYPES:
        reference = _event_reference(meta, obj)
        payment = _find_payment_for_event(
            db, provider=provider, reference=reference
        )
        organization_id = payment.organization_id
        if payment.status == "pending":
            payment.status = (
                "cancelled"
                if event_type in CANCELLED_EVENT_TYPES
                else "failed"
            )
            db.flush()
            audit_service.record(
                db,
                action=f"billing.payment.{payment.status}",
                resource_type="payment",
                result="success",
                organization_id=organization_id,
                actor_id=payment.user_id,
                resource_id=payment.reference,
                meta={"provider": provider, "event_type": event_type},
            )
        return _record_event(
            db,
            provider=provider,
            event=event,
            organization_id=organization_id,
            status="processed",
        )

    return _record_event(
        db,
        provider=provider,
        event=event,
        organization_id=organization_id,
        status="ignored",
    )
