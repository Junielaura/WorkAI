import pytest

from app.core.config import settings
from app.core.errors import AppError
from app.modules.billing.payment_provider import (
    MockProvider,
    StripeProvider,
    get_payment_provider,
)


def test_default_provider_is_mock(monkeypatch) -> None:
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "mock")
    assert isinstance(get_payment_provider(), MockProvider)


def test_stripe_provider_is_selected(monkeypatch) -> None:
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "stripe")
    assert isinstance(get_payment_provider(), StripeProvider)


def test_stripe_provider_requires_secret_key(monkeypatch) -> None:
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "stripe")
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "")
    provider = get_payment_provider()
    with pytest.raises(AppError):
        provider.create_customer("org-1", "billing@example.com")


def test_stripe_provider_requires_price_for_plan(monkeypatch) -> None:
    monkeypatch.setattr(settings, "STRIPE_PRICE_PREMIUM", "")
    provider = StripeProvider()
    with pytest.raises(AppError):
        provider._price_for("premium")
