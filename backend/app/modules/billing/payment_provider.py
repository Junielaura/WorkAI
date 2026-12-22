from __future__ import annotations

import importlib
from abc import ABC, abstractmethod
from typing import Any

from app.core.errors import AppError


class PaymentProvider(ABC):
    """Abstract base class for payment provider integrations."""

    @abstractmethod
    def create_customer(self, organization_id: str, email: str, name: str | None = None) -> str:
        """Create a customer in the payment provider. Returns the customer ID."""
        raise NotImplementedError

    @abstractmethod
    def create_subscription(
        self, customer_id: str, plan_code: str, trial_days: int | None = None
    ) -> dict[str, Any]:
        """Create a subscription for a customer. Returns the subscription object."""
        raise NotImplementedError

    @abstractmethod
    def cancel_subscription(self, subscription_id: str, cancel_at_period_end: bool = False) -> None:
        """Cancel a subscription."""
        raise NotImplementedError

    @abstractmethod
    def retrieve_subscription(self, subscription_id: str) -> dict[str, Any]:
        """Retrieve subscription status."""
        raise NotImplementedError


class MockProvider(PaymentProvider):
    """Stub payment provider that does nothing. Useful for development and testing."""

    def create_customer(self, organization_id: str, email: str, name: str | None = None) -> str:
        return f"mock_customer_{organization_id}"

    def create_subscription(
        self, customer_id: str, plan_code: str, trial_days: int | None = None
    ) -> dict[str, Any]:
        return {"id": f"mock_sub_{customer_id}", "status": "active", "plan": plan_code}

    def cancel_subscription(self, subscription_id: str, cancel_at_period_end: bool = False) -> None:
        pass  # no-op

    def retrieve_subscription(self, subscription_id: str) -> dict[str, Any]:
        return {"id": subscription_id, "status": "active", "plan": "mock"}


class StripeProvider(PaymentProvider):
    """Stripe-backed provider.

    Configured via ``STRIPE_SECRET_KEY`` and per-plan price IDs
    (``STRIPE_PRICE_FREE`` / ``STRIPE_PRICE_PREMIUM`` / ``STRIPE_PRICE_BUSINESS``).
    The ``stripe`` SDK is imported lazily so the service starts even when unconfigured;
    any attempt to use it without keys raises a clear :class:`AppError`.
    """

    def __init__(self) -> None:
        from app.core.config import get_settings

        self._settings = get_settings()

    def _client(self) -> Any:
        secret_key = (self._settings.STRIPE_SECRET_KEY or "").strip()
        if not secret_key:
            raise AppError("Stripe n'est pas configuré : renseignez STRIPE_SECRET_KEY.")
        try:
            stripe: Any = importlib.import_module("stripe")
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
            raise AppError("Le paquet 'stripe' n'est pas installé côté serveur.") from exc
        stripe.api_key = secret_key
        return stripe

    def _price_for(self, plan_code: str) -> str:
        mapping = {
            "free": self._settings.STRIPE_PRICE_FREE,
            "premium": self._settings.STRIPE_PRICE_PREMIUM,
            "business": self._settings.STRIPE_PRICE_BUSINESS,
        }
        price = (mapping.get(plan_code.lower(), "") or "").strip()
        if not price:
            raise AppError(f"Aucun prix Stripe configuré pour l'offre « {plan_code} ».")
        return price

    def create_customer(self, organization_id: str, email: str, name: str | None = None) -> str:
        stripe = self._client()
        customer = stripe.Customer.create(
            email=email,
            name=name,
            metadata={"organization_id": organization_id},
        )
        return str(customer["id"])

    def create_subscription(
        self, customer_id: str, plan_code: str, trial_days: int | None = None
    ) -> dict[str, Any]:
        stripe = self._client()
        subscription = stripe.Subscription.create(
            customer=customer_id,
            items=[{"price": self._price_for(plan_code)}],
            trial_period_days=trial_days,
        )
        return dict(subscription)

    def cancel_subscription(self, subscription_id: str, cancel_at_period_end: bool = False) -> None:
        stripe = self._client()
        stripe.Subscription.modify(
            subscription_id, cancel_at_period_end=cancel_at_period_end
        )

    def retrieve_subscription(self, subscription_id: str) -> dict[str, Any]:
        stripe = self._client()
        return dict(stripe.Subscription.retrieve(subscription_id))


def get_payment_provider() -> PaymentProvider:
    """Factory that returns the configured payment provider instance."""
    from app.core.config import get_settings

    settings = get_settings()
    provider_name = getattr(settings, "BILLING_PROVIDER", "mock").lower()

    if provider_name == "stripe":
        return StripeProvider()
    return MockProvider()
