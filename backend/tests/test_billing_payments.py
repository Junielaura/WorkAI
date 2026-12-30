import sys
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.core.errors import AppError
from app.modules.audit.models import AuditLog
from app.modules.billing.models import (
    CreditTransaction,
    CreditWallet,
    Invoice,
    Payment,
    PaymentWebhookEvent,
    Subscription,
)
from app.modules.billing.payment_provider import (
    MockProvider,
    StripeProvider,
    get_payment_provider,
)


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}


def _enable_stripe(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "stripe")
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "sk_test_secret")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test_secret")
    monkeypatch.setattr(settings, "STRIPE_PRICE_FREE", "price_free")
    monkeypatch.setattr(settings, "STRIPE_PRICE_PREMIUM", "price_premium")
    monkeypatch.setattr(settings, "STRIPE_PRICE_BUSINESS", "price_business")


def _event(
    event_id: str,
    event_type: str,
    obj: dict,
) -> dict:
    return {"id": event_id, "type": event_type, "data": {"object": obj}}


def _verify_returns(monkeypatch, event: dict) -> None:
    monkeypatch.setattr(
        StripeProvider,
        "verify_webhook",
        lambda self, payload, signature: event,
    )


def _wallet(db_session, organization_id: str) -> CreditWallet:
    return db_session.execute(
        select(CreditWallet).where(
            CreditWallet.organization_id == uuid.UUID(organization_id)
        )
    ).scalar_one()


def _subscription(db_session, organization_id: str) -> Subscription:
    return db_session.execute(
        select(Subscription).where(
            Subscription.organization_id == uuid.UUID(organization_id)
        )
    ).scalar_one()


def _create_pending_pack_payment(
    client: TestClient, register, monkeypatch, email: str
) -> tuple[dict, dict]:
    _enable_stripe(monkeypatch)
    monkeypatch.setattr(
        StripeProvider,
        "create_pack_payment",
        lambda self, **kwargs: {
            "id": "cs_test_pack",
            "payment_reference": "cs_test_pack",
            "status": "pending",
            "checkout_url": "https://checkout.test/pack",
        },
    )
    account = register(email=email)
    headers = _headers(account["access_token"], account["organization_id"])
    response = client.post(
        "/api/v1/billing/credits/packs/starter/purchase", headers=headers
    )
    assert response.status_code == 200, response.text
    return account, response.json()


def test_provider_selection_is_normalized_and_fails_closed(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "  StRiPe  ")
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "")
    assert isinstance(get_payment_provider(), StripeProvider)

    monkeypatch.setattr(settings, "BILLING_PROVIDER", "unknown-provider")
    with pytest.raises(AppError):
        get_payment_provider()

    monkeypatch.setattr(settings, "BILLING_PROVIDER", "mock")
    assert isinstance(get_payment_provider(), MockProvider)

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(AppError):
        get_payment_provider()


def test_production_stripe_requires_required_configuration(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "stripe")

    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test_secret")
    with pytest.raises(AppError):
        get_payment_provider()

    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "sk_test_secret")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "")
    with pytest.raises(AppError):
        get_payment_provider()

    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test_secret")
    assert isinstance(get_payment_provider(), StripeProvider)


def test_stripe_webhook_rejects_missing_and_invalid_signatures(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test_secret")

    missing = client.post("/api/v1/billing/webhooks/stripe", content=b"{}")
    assert missing.status_code == 400

    def reject(payload, signature, secret):
        raise ValueError("invalid signature")

    fake_stripe = SimpleNamespace(
        Webhook=SimpleNamespace(construct_event=reject)
    )
    monkeypatch.setitem(sys.modules, "stripe", fake_stripe)
    invalid = client.post(
        "/api/v1/billing/webhooks/stripe",
        content=b"{}",
        headers={"stripe-signature": "bad"},
    )
    assert invalid.status_code == 400


def test_stripe_webhook_accepts_valid_signature(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test_secret")
    captured: dict = {}

    def accept(payload, signature, secret):
        captured["payload"] = payload
        captured["signature"] = signature
        captured["secret"] = secret
        return _event("evt_signature_ok", "customer.created", {"id": "cus_1"})

    fake_stripe = SimpleNamespace(
        Webhook=SimpleNamespace(construct_event=accept)
    )
    monkeypatch.setitem(sys.modules, "stripe", fake_stripe)
    response = client.post(
        "/api/v1/billing/webhooks/stripe",
        content=b'{"id":"evt_signature_ok"}',
        headers={"stripe-signature": "good"},
    )
    assert response.status_code == 200, response.text
    assert captured["payload"] == b'{"id":"evt_signature_ok"}'
    assert captured["signature"] == "good"
    assert captured["secret"] == "whsec_test_secret"


def test_pending_stripe_pack_purchase_does_not_grant_until_webhook(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    account, body = _create_pending_pack_payment(
        client, register, monkeypatch, "payments-pack-pending@example.com"
    )
    headers = _headers(account["access_token"], account["organization_id"])
    organization_id = account["organization_id"]
    wallet = _wallet(db_session, organization_id)

    assert body["status"] == "pending"
    assert body["credits_added"] == 0
    assert body["checkout_url"] == "https://checkout.test/pack"
    assert body["payment_reference"]
    assert wallet.pack_balance == 0
    assert wallet.balance == 100

    payment = db_session.execute(
        select(Payment).where(Payment.reference == body["payment_reference"])
    ).scalar_one()
    assert payment.status == "pending"
    assert payment.provider_reference == "cs_test_pack"
    assert payment.amount_cents == 4900
    assert payment.currency == "EUR"
    assert (
        db_session.execute(select(func.count()).select_from(Invoice)).scalar_one()
        == 0
    )

    status = client.get(
        f"/api/v1/billing/payments/{body['payment_reference']}", headers=headers
    )
    assert status.status_code == 200, status.text
    assert status.json()["status"] == "pending"

    event = _event(
        "evt_pack_paid_1",
        "checkout.session.completed",
        {
            "id": "cs_test_pack",
            "payment_status": "paid",
            "amount_total": 4900,
            "currency": "eur",
            "customer": "cus_pack",
            "metadata": {
                "payment_reference": body["payment_reference"],
                "organization_id": organization_id,
                "pack_code": "starter",
                "user_id": account["user_id"],
            },
        },
    )
    _verify_returns(monkeypatch, event)
    confirmed = client.post(
        "/api/v1/billing/webhooks/stripe",
        json=event,
        headers={"stripe-signature": "valid"},
    )
    assert confirmed.status_code == 200, confirmed.text

    db_session.expire_all()
    db_session.refresh(payment)
    wallet = _wallet(db_session, organization_id)
    assert payment.status == "paid"
    assert payment.paid_at is not None
    assert wallet.pack_balance == 5000
    assert wallet.balance == 5100
    transactions = (
        db_session.execute(select(CreditTransaction)).scalars().all()
    )
    assert len(transactions) == 1
    assert transactions[0].reference == payment.reference
    assert transactions[0].amount == 5000
    invoice = db_session.execute(select(Invoice)).scalar_one()
    assert invoice.status == "paid"
    assert invoice.amount_cents == 4900
    assert invoice.currency == "EUR"
    assert invoice.payment_id == payment.id
    assert invoice.organization_id == uuid.UUID(organization_id)

    duplicate = client.post(
        "/api/v1/billing/webhooks/stripe",
        json=event,
        headers={"stripe-signature": "valid"},
    )
    assert duplicate.status_code == 200, duplicate.text
    db_session.expire_all()
    wallet = _wallet(db_session, organization_id)
    assert wallet.pack_balance == 5000
    assert (
        db_session.execute(select(func.count()).select_from(CreditTransaction)).scalar_one()
        == 1
    )
    assert (
        db_session.execute(select(func.count()).select_from(Invoice)).scalar_one()
        == 1
    )
    assert (
        db_session.execute(select(func.count()).select_from(PaymentWebhookEvent)).scalar_one()
        == 1
    )

    second_event = _event(
        "evt_pack_paid_2",
        "checkout.session.completed",
        event["data"]["object"],
    )
    _verify_returns(monkeypatch, second_event)
    second = client.post(
        "/api/v1/billing/webhooks/stripe",
        json=second_event,
        headers={"stripe-signature": "valid"},
    )
    assert second.status_code == 200, second.text
    db_session.expire_all()
    wallet = _wallet(db_session, organization_id)
    assert wallet.pack_balance == 5000
    assert (
        db_session.execute(select(func.count()).select_from(Invoice)).scalar_one()
        == 1
    )

    confirmed_status = client.get(
        f"/api/v1/billing/payments/{body['payment_reference']}", headers=headers
    )
    assert confirmed_status.status_code == 200
    assert confirmed_status.json()["status"] == "paid"

    by_id = client.get(
        f"/api/v1/billing/payments/{payment.id}", headers=headers
    )
    assert by_id.status_code == 200
    assert by_id.json()["status"] == "paid"


def test_webhook_validates_amount_currency_org_and_pack(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    account, body = _create_pending_pack_payment(
        client, register, monkeypatch, "payments-pack-validation@example.com"
    )
    organization_id = account["organization_id"]
    base_object = {
        "id": "cs_test_pack",
        "payment_status": "paid",
        "amount_total": 4900,
        "currency": "eur",
        "metadata": {
            "payment_reference": body["payment_reference"],
            "organization_id": organization_id,
            "pack_code": "starter",
            "user_id": account["user_id"],
        },
    }

    invalid_objects = [
        {**base_object, "amount_total": 100},
        {**base_object, "currency": "usd"},
        {
            **base_object,
            "metadata": {**base_object["metadata"], "organization_id": str(uuid.uuid4())},
        },
        {
            **base_object,
            "metadata": {**base_object["metadata"], "pack_code": "pro"},
        },
    ]
    for index, obj in enumerate(invalid_objects):
        event = _event(
            f"evt_invalid_{index}", "checkout.session.completed", obj
        )
        _verify_returns(monkeypatch, event)
        response = client.post(
            "/api/v1/billing/webhooks/stripe",
            json=event,
            headers={"stripe-signature": "valid"},
        )
        assert response.status_code == 400, response.text

    db_session.expire_all()
    wallet = _wallet(db_session, organization_id)
    assert wallet.pack_balance == 0
    assert (
        db_session.execute(select(func.count()).select_from(Invoice)).scalar_one()
        == 0
    )
    payment = db_session.execute(
        select(Payment).where(Payment.reference == body["payment_reference"])
    ).scalar_one()
    assert payment.status == "pending"


def test_stripe_plan_change_is_deferred_until_confirmed_webhook(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    _enable_stripe(monkeypatch)
    monkeypatch.setattr(
        StripeProvider,
        "change_plan",
        lambda self, **kwargs: {
            "id": "cs_test_plan",
            "payment_reference": "cs_test_plan",
            "status": "pending",
            "checkout_url": "https://checkout.test/plan",
        },
    )
    account = register(email="payments-plan-deferred@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    organization_id = account["organization_id"]

    changed = client.post(
        "/api/v1/billing/change-plan",
        headers=headers,
        json={"plan_code": "premium"},
    )
    assert changed.status_code == 200, changed.text
    body = changed.json()
    assert body["plan"]["code"] == "free"
    assert body["payment_status"] == "pending"
    assert body["payment_reference"]
    assert body["checkout_url"] == "https://checkout.test/plan"

    db_session.expire_all()
    subscription = _subscription(db_session, organization_id)
    wallet = _wallet(db_session, organization_id)
    assert subscription.plan.code == "free"
    assert wallet.monthly_balance == 100
    payment = db_session.execute(
        select(Payment).where(Payment.reference == body["payment_reference"])
    ).scalar_one()
    assert payment.kind == "plan_change"
    assert payment.plan_code == "premium"
    assert payment.status == "pending"
    assert payment.amount_cents == 4900
    assert (
        db_session.execute(select(func.count()).select_from(Invoice)).scalar_one()
        == 0
    )

    invalid_event = _event(
        "evt_plan_wrong",
        "checkout.session.completed",
        {
            "id": "cs_test_plan",
            "payment_status": "paid",
            "amount_total": 4900,
            "currency": "eur",
            "metadata": {
                "payment_reference": body["payment_reference"],
                "organization_id": organization_id,
                "plan_code": "business",
                "user_id": account["user_id"],
            },
        },
    )
    _verify_returns(monkeypatch, invalid_event)
    rejected = client.post(
        "/api/v1/billing/webhooks/stripe",
        json=invalid_event,
        headers={"stripe-signature": "valid"},
    )
    assert rejected.status_code == 400

    event = _event(
        "evt_plan_paid",
        "checkout.session.completed",
        {
            "id": "cs_test_plan",
            "payment_status": "paid",
            "amount_total": 4900,
            "currency": "eur",
            "customer": "cus_plan",
            "subscription": "sub_plan",
            "metadata": {
                "payment_reference": body["payment_reference"],
                "organization_id": organization_id,
                "plan_code": "premium",
                "user_id": account["user_id"],
            },
        },
    )
    _verify_returns(monkeypatch, event)
    confirmed = client.post(
        "/api/v1/billing/webhooks/stripe",
        json=event,
        headers={"stripe-signature": "valid"},
    )
    assert confirmed.status_code == 200, confirmed.text

    db_session.expire_all()
    subscription = _subscription(db_session, organization_id)
    wallet = _wallet(db_session, organization_id)
    db_session.refresh(payment)
    assert subscription.plan.code == "premium"
    assert subscription.provider_customer_id == "cus_plan"
    assert subscription.provider_subscription_id == "sub_plan"
    assert wallet.monthly_balance == 5000
    assert wallet.balance == 5000
    assert payment.status == "paid"
    invoice = db_session.execute(select(Invoice)).scalar_one()
    assert invoice.status == "paid"
    assert invoice.amount_cents == 4900
    assert payment.id == invoice.payment_id
    audits = (
        db_session.execute(
            select(AuditLog).where(
                AuditLog.organization_id == uuid.UUID(organization_id),
                AuditLog.action == "billing.payment.confirmed",
            )
        )
        .scalars()
        .all()
    )
    assert len(audits) == 1

    duplicate = client.post(
        "/api/v1/billing/webhooks/stripe",
        json=event,
        headers={"stripe-signature": "valid"},
    )
    assert duplicate.status_code == 200, duplicate.text
    db_session.expire_all()
    assert (
        db_session.execute(select(func.count()).select_from(Invoice)).scalar_one()
        == 1
    )
    assert (
        db_session.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.action == "billing.payment.confirmed")
        ).scalar_one()
        == 1
    )


def test_mock_plan_change_remains_immediate(
    client: TestClient, register, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "mock")
    account = register(email="payments-plan-mock@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    changed = client.post(
        "/api/v1/billing/change-plan",
        headers=headers,
        json={"plan_code": "business"},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["plan"]["code"] == "business"

    subscription = client.get(
        "/api/v1/billing/subscription", headers=headers
    )
    assert subscription.status_code == 200, subscription.text
    assert subscription.json()["plan"]["code"] == "business"


def test_webhook_marks_payment_failed_or_cancelled(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    account, body = _create_pending_pack_payment(
        client, register, monkeypatch, "payments-pack-cancel@example.com"
    )
    headers = _headers(account["access_token"], account["organization_id"])
    payment = db_session.execute(
        select(Payment).where(Payment.reference == body["payment_reference"])
    ).scalar_one()

    expired = _event(
        "evt_pack_expired",
        "checkout.session.expired",
        {
            "id": "cs_test_pack",
            "metadata": {
                "payment_reference": body["payment_reference"],
                "organization_id": account["organization_id"],
                "pack_code": "starter",
            },
        },
    )
    _verify_returns(monkeypatch, expired)
    response = client.post(
        "/api/v1/billing/webhooks/stripe",
        json=expired,
        headers={"stripe-signature": "valid"},
    )
    assert response.status_code == 200, response.text
    db_session.expire_all()
    db_session.refresh(payment)
    assert payment.status == "cancelled"

    status = client.get(
        f"/api/v1/billing/payments/{payment.reference}", headers=headers
    )
    assert status.status_code == 200
    assert status.json()["status"] == "cancelled"
