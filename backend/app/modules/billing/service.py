import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.billing.models import (
    CreditTransaction,
    CreditWallet,
    Plan,
    PlanFeature,
    Subscription,
)
from app.modules.dashboards.models import Dashboard
from app.modules.documents.models import Document
from app.modules.organizations.models import Membership
from app.modules.reports.models import Report

DEFAULT_PLANS: tuple[dict, ...] = (
    {
        "code": "free",
        "name": "Free",
        "description": "Découvrir la plateforme et structurer vos premiers documents.",
        "price_monthly": 0.0,
        "sort_order": 0,
        "features": (
            ("documents", "50 documents", 50, "documents"),
            ("dashboards", "3 tableaux de bord", 3, "tableaux"),
            ("reports", "5 rapports périodiques", 5, "rapports"),
            ("members", "5 membres", 5, "membres"),
            ("ai_credits", "100 crédits IA / mois", 100, "crédits"),
        ),
    },
    {
        "code": "premium",
        "name": "Premium",
        "description": "Pour les équipes qui produisent et automatisent leurs analyses.",
        "price_monthly": 49.0,
        "sort_order": 1,
        "features": (
            ("documents", "Documents illimités", None, "documents"),
            ("dashboards", "Tableaux de bord illimités", None, "tableaux"),
            ("reports", "Rapports illimités et exports DOCX/PDF/XLSX", None, "rapports"),
            ("members", "20 membres", 20, "membres"),
            ("ai_credits", "5 000 crédits IA / mois", 5000, "crédits"),
        ),
    },
    {
        "code": "business",
        "name": "Business",
        "description": "Pour les organisations exigeantes en contrôle et intégrations.",
        "price_monthly": 149.0,
        "sort_order": 2,
        "features": (
            ("documents", "Documents illimités", None, "documents"),
            ("dashboards", "Tableaux de bord illimités", None, "tableaux"),
            ("reports", "Rapports et exports illimités", None, "rapports"),
            ("members", "Membres illimités", None, "membres"),
            ("ai_credits", "Crédits IA personnalisés", None, "crédits"),
            ("connectors", "Connecteurs et API avancée", None, "connecteurs"),
        ),
    },
)


def ensure_default_plans(db: Session) -> None:
    codes = [definition["code"] for definition in DEFAULT_PLANS]
    existing = {
        plan.code
        for plan in db.execute(select(Plan).where(Plan.code.in_(codes))).scalars().all()
    }
    for definition in DEFAULT_PLANS:
        if definition["code"] in existing:
            continue
        plan = Plan(
            code=definition["code"],
            name=definition["name"],
            description=definition["description"],
            price_monthly=definition["price_monthly"],
            currency="EUR",
            is_public=True,
            is_active=True,
            sort_order=definition["sort_order"],
            features=[
                PlanFeature(
                    key=key,
                    label=label,
                    limit_value=limit_value,
                    unit=unit,
                    sort_order=index,
                )
                for index, (key, label, limit_value, unit) in enumerate(
                    definition["features"]
                )
            ],
        )
        db.add(plan)
    db.flush()


def list_public_plans(db: Session) -> list[Plan]:
    ensure_default_plans(db)
    return list(
        db.execute(
            select(Plan)
            .where(Plan.is_public.is_(True), Plan.is_active.is_(True))
            .order_by(Plan.sort_order, Plan.name)
        )
        .scalars()
        .all()
    )


def get_plan_by_code(db: Session, code: str) -> Plan | None:
    ensure_default_plans(db)
    return db.execute(select(Plan).where(Plan.code == code)).scalar_one_or_none()


def assign_plan(
    db: Session, *, organization_id: uuid.UUID, plan_code: str = "free"
) -> Subscription:
    existing = db.execute(
        select(Subscription).where(Subscription.organization_id == organization_id)
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    plan = get_plan_by_code(db, plan_code)
    if plan is None:
        raise ValueError(f"Unknown plan: {plan_code}")
    subscription = Subscription(
        organization_id=organization_id,
        plan_id=plan.id,
        status="active",
        started_at=datetime.now(UTC),
        current_period_end=None,
    )
    db.add(subscription)
    db.flush()
    get_or_create_wallet(db, organization_id=organization_id, initial_balance=100)
    return subscription


def get_subscription(db: Session, organization_id: uuid.UUID) -> Subscription | None:
    return db.execute(
        select(Subscription).where(Subscription.organization_id == organization_id)
    ).scalar_one_or_none()


def get_or_create_wallet(
    db: Session, *, organization_id: uuid.UUID, initial_balance: int = 0
) -> CreditWallet:
    wallet = db.execute(
        select(CreditWallet).where(CreditWallet.organization_id == organization_id)
    ).scalar_one_or_none()
    if wallet is None:
        wallet = CreditWallet(
            organization_id=organization_id, balance=initial_balance
        )
        db.add(wallet)
        db.flush()
    return wallet


def _used_metric(db: Session, organization_id: uuid.UUID, metric: str) -> int:
    model: type[Any] | None = {
        "documents": Document,
        "dashboards": Dashboard,
        "reports": Report,
        "members": Membership,
    }.get(metric)
    if model is None:
        return 0
    return int(
        db.execute(
            select(func.count())
            .select_from(model)
            .where(model.organization_id == organization_id)
        ).scalar_one()
    )


def usage_summary(db: Session, *, organization_id: uuid.UUID) -> dict:
    subscription = get_subscription(db, organization_id)
    if subscription is None:
        raise AppError("Aucun abonnement actif pour cette organisation.")
    wallet = get_or_create_wallet(db, organization_id=organization_id, initial_balance=100)
    features = []
    for feature in subscription.plan.features:
        if feature.key == "ai_credits":
            used = max(0, 100 - wallet.balance)
        else:
            used = _used_metric(db, organization_id, feature.key)
        remaining = (
            None if feature.limit_value is None else max(feature.limit_value - used, 0)
        )
        features.append(
            {
                "key": feature.key,
                "label": feature.label,
                "limit": feature.limit_value,
                "used": used,
                "remaining": remaining,
                "unit": feature.unit,
            }
        )
    return {
        "plan": subscription.plan,
        "period": datetime.now(UTC).strftime("%Y-%m"),
        "features": features,
        "credits": {"balance": wallet.balance},
    }


def change_plan(
    db: Session, *, organization_id: uuid.UUID, plan_code: str
) -> Subscription:
    subscription = get_subscription(db, organization_id)
    if subscription is None:
        raise AppError("Aucun abonnement à modifier.")
    plan = get_plan_by_code(db, plan_code)
    if plan is None or not plan.is_active:
        raise AppError("Offre inconnue ou inactive.")
    subscription.plan_id = plan.id
    subscription.plan = plan
    subscription.status = "active"
    db.flush()

    # Adjust credit wallet balance based on new plan's ai_credits feature
    wallet = get_or_create_wallet(db, organization_id=organization_id, initial_balance=100)
    for feature in plan.features:
        if feature.key == "ai_credits":
            # Set balance to the new plan's limit; keep existing usage history
            wallet.balance = feature.limit_value if feature.limit_value is not None else 100
            db.flush()
            break

    # TODO: integrate with payment provider when BILLING_PROVIDER != mock
    # get_payment_provider().update_subscription(...)

    return subscription


def consume_credits(
    db: Session,
    *,
    organization_id: uuid.UUID,
    amount: int,
    reason: str,
    user_id: uuid.UUID | None = None,
) -> CreditWallet:
    wallet = get_or_create_wallet(db, organization_id=organization_id, initial_balance=100)
    if amount <= 0:
        raise AppError("Le montant doit être positif.")
    if wallet.balance < amount:
        raise AppError("Crédits IA insuffisants.")
    wallet.balance -= amount
    db.add(
        CreditTransaction(
            organization_id=organization_id,
            amount=-amount,
            reason=reason,
            created_by=user_id,
        )
    )
    db.flush()
    return wallet


def list_credit_transactions(
    db: Session, *, organization_id: uuid.UUID
) -> list[CreditTransaction]:
    return list(
        db.execute(
            select(CreditTransaction)
            .where(CreditTransaction.organization_id == organization_id)
            .order_by(CreditTransaction.created_at.desc())
        )
        .scalars()
        .all()
    )
