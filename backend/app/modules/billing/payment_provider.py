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

    @abstractmethod
    def create_pack_payment(
        self,
        *,
        organization_id: str,
        pack_code: str,
        pack_name: str,
        credits: int,
        price_eur: float,
        currency: str = "EUR",
        user_id: str | None = None,
        payment_reference: str | None = None,
    ) -> dict[str, Any]:
        """Create a one-shot payment for a credit pack."""
        raise NotImplementedError

    def change_plan(
        self,
        *,
        organization_id: str,
        plan_code: str,
        plan_name: str,
        price_eur: float,
        currency: str = "EUR",
        user_id: str | None = None,
        payment_reference: str | None = None,
        customer_id: str | None = None,
        provider_subscription_id: str | None = None,
    ) -> dict[str, Any]:
        """Start a plan change payment or apply a provider subscription update."""
        raise AppError("Le fournisseur de paiement ne prend pas en charge les changements d'offre.")

    def verify_webhook(self, payload: bytes, signature: str | None) -> dict[str, Any]:
        """Verify and decode an incoming webhook event."""
        raise AppError("Le fournisseur de paiement ne prend pas en charge les webhooks.")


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

    def create_pack_payment(
        self,
        *,
        organization_id: str,
        pack_code: str,
        pack_name: str,
        credits: int,
        price_eur: float,
        currency: str = "EUR",
        user_id: str | None = None,
        payment_reference: str | None = None,
    ) -> dict[str, Any]:
        import uuid

        reference = payment_reference or f"mock_pack_{uuid.uuid4().hex}"
        return {
            "id": reference,
            "payment_reference": reference,
            "status": "paid",
            "checkout_url": None,
            "pack_code": pack_code,
            "credits": credits,
        }

    def change_plan(
        self,
        *,
        organization_id: str,
        plan_code: str,
        plan_name: str,
        price_eur: float,
        currency: str = "EUR",
        user_id: str | None = None,
        payment_reference: str | None = None,
        customer_id: str | None = None,
        provider_subscription_id: str | None = None,
    ) -> dict[str, Any]:
        import uuid

        reference = payment_reference or f"mock_plan_{uuid.uuid4().hex}"
        return {
            "id": reference,
            "payment_reference": reference,
            "status": "paid",
            "checkout_url": None,
            "plan_code": plan_code,
        }

    def verify_webhook(self, payload: bytes, signature: str | None) -> dict[str, Any]:
        raise AppError("Le fournisseur mock ne prend pas en charge les webhooks.")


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

    def _base_url(self) -> str:
        origins = getattr(self._settings, "CORS_ORIGINS", None) or [
            "http://localhost:3000"
        ]
        return str(origins[0]).rstrip("/")

    def create_pack_payment(
        self,
        *,
        organization_id: str,
        pack_code: str,
        pack_name: str,
        credits: int,
        price_eur: float,
        currency: str = "EUR",
        user_id: str | None = None,
        payment_reference: str | None = None,
    ) -> dict[str, Any]:
        stripe = self._client()
        base_url = self._base_url()
        metadata = {
            "organization_id": organization_id,
            "pack_code": pack_code,
            "user_id": user_id or "",
        }
        if payment_reference:
            metadata["payment_reference"] = payment_reference
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[
                {
                    "price_data": {
                        "currency": currency.lower(),
                        "product_data": {"name": pack_name},
                        "unit_amount": int(round(price_eur * 100)),
                    },
                    "quantity": 1,
                }
            ],
            metadata=metadata,
            client_reference_id=payment_reference,
            success_url=(
                f"{base_url}/settings?tab=billing&purchase=success"
                "&session_id={CHECKOUT_SESSION_ID}"
            ),
            cancel_url=f"{base_url}/settings?tab=billing&purchase=cancelled",
        )
        return {
            "id": str(session["id"]),
            "payment_reference": str(session["id"]),
            "status": "pending",
            "checkout_url": session.get("url"),
        }

    def change_plan(
        self,
        *,
        organization_id: str,
        plan_code: str,
        plan_name: str,
        price_eur: float,
        currency: str = "EUR",
        user_id: str | None = None,
        payment_reference: str | None = None,
        customer_id: str | None = None,
        provider_subscription_id: str | None = None,
    ) -> dict[str, Any]:
        stripe = self._client()
        metadata = {
            "organization_id": organization_id,
            "plan_code": plan_code,
            "user_id": user_id or "",
        }
        if payment_reference:
            metadata["payment_reference"] = payment_reference

        if provider_subscription_id:
            subscription = stripe.Subscription.retrieve(provider_subscription_id)
            items = _as_dict(subscription).get("items", {}).get("data", [])
            if not items:
                raise AppError("Abonnement Stripe introuvable ou sans ligne de prix.")
            stripe.Subscription.modify(
                provider_subscription_id,
                items=[{"id": items[0]["id"], "price": self._price_for(plan_code)}],
                metadata=metadata,
            )
            return {
                "id": provider_subscription_id,
                "payment_reference": payment_reference or provider_subscription_id,
                "status": "paid",
                "checkout_url": None,
            }

        base_url = self._base_url()
        session = stripe.checkout.Session.create(
            mode="subscription",
            customer=customer_id or None,
            client_reference_id=payment_reference,
            line_items=[{"price": self._price_for(plan_code), "quantity": 1}],
            metadata=metadata,
            subscription_data={"metadata": metadata},
            success_url=(
                f"{base_url}/settings?tab=billing&plan=success"
                "&session_id={CHECKOUT_SESSION_ID}"
            ),
            cancel_url=f"{base_url}/settings?tab=billing&plan=cancelled",
        )
        return {
            "id": str(session["id"]),
            "payment_reference": str(session["id"]),
            "status": "pending",
            "checkout_url": session.get("url"),
        }

    def verify_webhook(self, payload: bytes, signature: str | None) -> dict[str, Any]:
        secret = (self._settings.STRIPE_WEBHOOK_SECRET or "").strip()
        if not secret:
            raise AppError("Stripe webhook non configuré : renseignez STRIPE_WEBHOOK_SECRET.")
        if not signature:
            raise AppError("Signature de webhook Stripe manquante.")
        try:
            stripe: Any = importlib.import_module("stripe")
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
            raise AppError("Le paquet 'stripe' n'est pas installé côté serveur.") from exc
        try:
            event = stripe.Webhook.construct_event(payload, signature, secret)
        except Exception as exc:
            raise AppError("Signature de webhook Stripe invalide.") from exc
        if isinstance(event, dict):
            return event
        to_dict = getattr(event, "to_dict_recursive", None)
        if callable(to_dict):
            return dict(to_dict())
        return dict(event)


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    to_dict = getattr(value, "to_dict_recursive", None)
    if callable(to_dict):
        return dict(to_dict())
    return dict(value)


def get_payment_provider() -> PaymentProvider:
    """Factory that returns the configured payment provider instance."""
    from app.core.config import get_settings

    settings = get_settings()
    provider_name = str(getattr(settings, "BILLING_PROVIDER", "") or "").strip().lower()
    environment = str(getattr(settings, "ENVIRONMENT", "") or "").strip().lower()
    is_production = environment in {"production", "prod"}

    if provider_name == "mock":
        if is_production:
            raise AppError(
                "Le fournisseur de paiement mock est interdit en production."
            )
        return MockProvider()
    if provider_name == "stripe":
        if is_production:
            if not (settings.STRIPE_SECRET_KEY or "").strip():
                raise AppError(
                    "Stripe n'est pas configuré : renseignez STRIPE_SECRET_KEY."
                )
            if not (settings.STRIPE_WEBHOOK_SECRET or "").strip():
                raise AppError(
                    "Stripe n'est pas configuré : renseignez STRIPE_WEBHOOK_SECRET."
                )
        return StripeProvider()
    raise AppError(
        f"Fournisseur de paiement inconnu : « {provider_name or '(vide)'} »."
    )
