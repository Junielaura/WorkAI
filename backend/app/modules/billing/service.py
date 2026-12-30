import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.billing import credits as credits_service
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
            ("workflow_runs", "20 exécutions de workflow / mois", 20, "exécutions"),
            (
                "storage_bytes",
                "100 Mo de stockage",
                100 * 1024 * 1024,
                "octets",
            ),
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
            ("workflow_runs", "500 exécutions de workflow / mois", 500, "exécutions"),
            (
                "storage_bytes",
                "5 Go de stockage",
                5 * 1024 * 1024 * 1024,
                "octets",
            ),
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
            ("workflow_runs", "Exécutions de workflow illimitées", None, "exécutions"),
            (
                "storage_bytes",
                "50 Go de stockage",
                50 * 1024 * 1024 * 1024,
                "octets",
            ),
            ("ai_credits", "Crédits IA personnalisés", None, "crédits"),
            ("connectors", "Connecteurs et API avancée", None, "connecteurs"),
        ),
    },
)


def ensure_default_plans(db: Session) -> None:
    codes = [definition["code"] for definition in DEFAULT_PLANS]
    existing = {
        plan.code: plan
        for plan in db.execute(select(Plan).where(Plan.code.in_(codes))).scalars().all()
    }
    for definition in DEFAULT_PLANS:
        plan = existing.get(definition["code"])
        if plan is None:
            plan = Plan(
                code=definition["code"],
                name=definition["name"],
                description=definition["description"],
                price_monthly=definition["price_monthly"],
                currency="EUR",
                is_public=True,
                is_active=True,
                sort_order=definition["sort_order"],
                features=[],
            )
            db.add(plan)
            db.flush()
            existing_keys: set[str] = set()
        else:
            if plan.is_customized:
                continue
            existing_keys = {feature.key for feature in plan.features}
        for index, (key, label, limit_value, unit) in enumerate(
            definition["features"]
        ):
            if key in existing_keys:
                continue
            plan.features.append(
                PlanFeature(
                    key=key,
                    label=label,
                    limit_value=limit_value,
                    unit=unit,
                    sort_order=index,
                )
            )
    db.flush()


def plan_snapshot(plan: Plan) -> dict[str, Any]:
    return {
        "id": str(plan.id),
        "code": plan.code,
        "name": plan.name,
        "description": plan.description,
        "price_monthly": plan.price_monthly,
        "currency": plan.currency,
        "features": [
            {
                "key": feature.key,
                "label": feature.label,
                "limit_value": feature.limit_value,
                "unit": feature.unit,
                "sort_order": feature.sort_order,
            }
            for feature in sorted(plan.features, key=lambda item: item.sort_order)
        ],
    }


def effective_plan_snapshot(subscription: Subscription) -> dict[str, Any]:
    if subscription.plan_snapshot:
        return dict(subscription.plan_snapshot)
    return plan_snapshot(subscription.plan)


def snapshot_subscription(subscription: Subscription) -> dict[str, Any]:
    if not subscription.plan_snapshot:
        subscription.plan_snapshot = plan_snapshot(subscription.plan)
    return dict(subscription.plan_snapshot)


def subscription_out(subscription: Subscription) -> dict[str, Any]:
    return {
        "id": subscription.id,
        "status": subscription.status,
        "started_at": subscription.started_at,
        "current_period_end": subscription.current_period_end,
        "plan": effective_plan_snapshot(subscription),
        "plan_snapshot": subscription.plan_snapshot,
        "payment_reference": getattr(subscription, "payment_reference", None),
        "payment_status": getattr(subscription, "payment_status", None),
        "checkout_url": getattr(subscription, "checkout_url", None),
    }


def apply_plan(db: Session, subscription: Subscription, plan: Plan) -> None:
    subscription.plan_id = plan.id
    subscription.plan = plan
    subscription.status = "active"
    subscription.plan_snapshot = plan_snapshot(plan)
    db.flush()

    wallet = get_or_create_wallet(db, organization_id=subscription.organization_id)
    for feature in plan.features:
        if feature.key == "ai_credits":
            if feature.limit_value is not None:
                wallet.monthly_balance = feature.limit_value
                wallet.period_start = datetime.now(UTC).replace(
                    day=1, hour=0, minute=0, second=0, microsecond=0
                )
            wallet.balance = wallet.monthly_balance + wallet.pack_balance
            db.flush()
            break


def plan_feature_limit(
    db: Session, organization_id: uuid.UUID, key: str
) -> int | None:
    subscription = get_subscription(db, organization_id)
    if subscription is None:
        return 0
    for feature in effective_plan_snapshot(subscription)["features"]:
        if feature["key"] == key:
            return feature["limit_value"]
    return None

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
    get_or_create_wallet(db, organization_id=organization_id)
    return subscription


def get_subscription(db: Session, organization_id: uuid.UUID) -> Subscription | None:
    return db.execute(
        select(Subscription).where(Subscription.organization_id == organization_id)
    ).scalar_one_or_none()


def get_or_create_wallet(
    db: Session, *, organization_id: uuid.UUID, initial_balance: int | None = None
) -> CreditWallet:
    return credits_service.get_or_create_wallet(
        db,
        organization_id=organization_id,
        initial_balance=initial_balance,
    )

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
    from app.modules.billing import quotas

    subscription = get_subscription(db, organization_id)
    if subscription is None:
        raise AppError("Aucun abonnement actif pour cette organisation.")
    ensure_default_plans(db)
    subscription = get_subscription(db, organization_id)
    assert subscription is not None
    wallet = get_or_create_wallet(db, organization_id=organization_id)
    effective_plan = effective_plan_snapshot(subscription)
    features = []
    over_quota_features: list[str] = []
    for feature in effective_plan["features"]:
        limit = feature.get("limit_value")
        key = feature["key"]
        if key == "ai_credits":
            if limit is None:
                used = 0
            else:
                used = max(0, limit - wallet.monthly_balance)
        else:
            used = quotas.used_for(db, organization_id, key)
        remaining = None if limit is None else max(limit - used, 0)
        if limit is not None and used > limit:
            over_quota_features.append(key)
        features.append(
            {
                "key": key,
                "label": feature["label"],
                "limit": limit,
                "used": used,
                "remaining": remaining,
                "unit": feature.get("unit"),
            }
        )
    return {
        "plan": effective_plan,
        "period": datetime.now(UTC).strftime("%Y-%m"),
        "features": features,
        "over_quota": bool(over_quota_features),
        "over_quota_features": over_quota_features,
        "credits": {
            "balance": wallet.balance,
            "monthly_balance": wallet.monthly_balance,
            "pack_balance": wallet.pack_balance,
            "period_start": wallet.period_start,
        },
    }


def change_plan(
    db: Session,
    *,
    organization_id: uuid.UUID,
    plan_code: str,
    user_id: uuid.UUID | None = None,
) -> Subscription:
    from app.modules.billing import payments

    return payments.change_plan(
        db,
        organization_id=organization_id,
        plan_code=plan_code,
        user_id=user_id,
    )


def consume_credits(
    db: Session,
    *,
    organization_id: uuid.UUID,
    amount: int,
    reason: str,
    user_id: uuid.UUID | None = None,
) -> CreditWallet:
    from app.core.config import settings

    return credits_service.charge_credits(
        db,
        organization_id=organization_id,
        amount=amount,
        reason=reason,
        kind="manual_consume",
        user_id=user_id,
        cost_eur=amount * float(getattr(settings, "CREDIT_EUR_VALUE", 0.01)),
    )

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


def purchase_credit_pack(
    db: Session,
    *,
    organization_id: uuid.UUID,
    pack_code: str,
    user_id: uuid.UUID | None = None,
) -> dict:
    from app.modules.billing import payments

    return payments.purchase_credit_pack(
        db,
        organization_id=organization_id,
        pack_code=pack_code,
        user_id=user_id,
    )
