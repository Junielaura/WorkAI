from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.pricing import credits_for_cost, estimate_llm_cost_eur, llm_cost_eur
from app.core.config import settings
from app.core.errors import AppError, NotFoundError, QuotaExceededError
from app.modules.assistant.models import AiUsageEvent
from app.modules.billing.models import (
    CreditPack,
    CreditTransaction,
    CreditWallet,
    Plan,
    PlanFeature,
    Subscription,
)

DEFAULT_PACKS: tuple[dict, ...] = (
    {
        "code": "starter",
        "name": "Pack Starter",
        "credits": 5000,
        "price_eur": 49.0,
    },
    {
        "code": "pro",
        "name": "Pack Pro",
        "credits": 15000,
        "price_eur": 129.0,
    },
    {
        "code": "scale",
        "name": "Pack Scale",
        "credits": 50000,
        "price_eur": 399.0,
    },
)


@dataclass
class LlmReservation:
    organization_id: uuid.UUID
    reserved_credits: int
    cost_eur: float
    reference: str
    monthly_used: int
    pack_used: int
    provider: str = ""
    model: str = ""
    operation: str = ""
    metadata: dict = field(default_factory=dict)


def _period_start(now: datetime | None = None) -> datetime:
    current = now or datetime.now(UTC)
    return current.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _sync_balance(wallet: CreditWallet) -> None:
    wallet.balance = wallet.monthly_balance + wallet.pack_balance


def _plan_credit_allocation(db: Session, organization_id: uuid.UUID) -> int | None:
    row = db.execute(
        select(PlanFeature.limit_value)
        .join(Plan, PlanFeature.plan_id == Plan.id)
        .join(Subscription, Subscription.plan_id == Plan.id)
        .where(
            Subscription.organization_id == organization_id,
            PlanFeature.key == "ai_credits",
        )
    ).first()
    if row is None:
        return 0
    return row[0]


def rollover_if_needed(db: Session, wallet: CreditWallet) -> CreditWallet:
    current_period = _period_start()
    stored = wallet.period_start
    if stored is not None and stored.tzinfo is None:
        stored = stored.replace(tzinfo=UTC)
    if stored is not None and (stored.year, stored.month) == (
        current_period.year,
        current_period.month,
    ):
        return wallet
    allocation = _plan_credit_allocation(db, wallet.organization_id)
    if allocation is not None:
        wallet.monthly_balance = allocation
    wallet.period_start = current_period
    _sync_balance(wallet)
    db.flush()
    return wallet


def get_or_create_wallet(
    db: Session,
    *,
    organization_id: uuid.UUID,
    initial_balance: int | None = None,
) -> CreditWallet:
    wallet = db.execute(
        select(CreditWallet).where(CreditWallet.organization_id == organization_id)
    ).scalar_one_or_none()
    if wallet is not None:
        return rollover_if_needed(db, wallet)
    allocation = _plan_credit_allocation(db, organization_id)
    initial = initial_balance
    if initial is None:
        initial = allocation if allocation is not None else 0
    wallet = CreditWallet(
        organization_id=organization_id,
        balance=initial,
        monthly_balance=initial,
        pack_balance=0,
        period_start=_period_start(),
    )
    db.add(wallet)
    db.flush()
    return wallet


def _debit(wallet: CreditWallet, amount: int) -> tuple[int, int]:
    if amount <= 0:
        return 0, 0
    if wallet.balance < amount:
        raise QuotaExceededError("Crédits IA insuffisants.")
    monthly_used = min(wallet.monthly_balance, amount)
    pack_used = amount - monthly_used
    wallet.monthly_balance -= monthly_used
    wallet.pack_balance -= pack_used
    _sync_balance(wallet)
    return monthly_used, pack_used


def _refund(
    wallet: CreditWallet,
    *,
    monthly_used: int,
    pack_used: int,
) -> None:
    wallet.monthly_balance += monthly_used
    wallet.pack_balance += pack_used
    _sync_balance(wallet)


def ensure_credits_available(
    db: Session,
    *,
    organization_id: uuid.UUID,
    amount: int,
) -> None:
    if amount <= 0:
        return
    wallet = get_or_create_wallet(db, organization_id=organization_id)
    if wallet.balance < amount:
        raise QuotaExceededError("Crédits IA insuffisants.")


def charge_credits(
    db: Session,
    *,
    organization_id: uuid.UUID,
    amount: int,
    reason: str,
    kind: str = "manual_consume",
    user_id: uuid.UUID | None = None,
    cost_eur: float = 0.0,
    reference: str | None = None,
    meta: dict | None = None,
) -> CreditWallet:
    if amount <= 0:
        raise AppError("Le montant doit être positif.")
    wallet = get_or_create_wallet(db, organization_id=organization_id)
    if wallet.balance < amount:
        raise QuotaExceededError("Crédits IA insuffisants.")
    _debit(wallet, amount)
    db.add(
        CreditTransaction(
            organization_id=organization_id,
            amount=-amount,
            reason=reason,
            created_by=user_id,
            kind=kind,
            cost_eur=cost_eur,
            balance_after=wallet.balance,
            reference=reference,
            meta=meta,
        )
    )
    db.flush()
    return wallet


def _create_usage_event(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID | None,
    operation: str,
    category: str,
    provider: str,
    model: str,
    quantity: int,
    unit: str,
    cost_eur: float,
    credits_charged: int,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: int = 0,
) -> AiUsageEvent:
    event = AiUsageEvent(
        organization_id=organization_id,
        user_id=user_id,
        operation=operation,
        provider=provider,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
        cost_estimate=cost_eur,
        latency_ms=latency_ms,
        category=category,
        quantity=quantity,
        unit=unit,
        credits_charged=credits_charged,
        created_at=datetime.now(UTC),
    )
    db.add(event)
    db.flush()
    return event


def record_usage_event(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID | None,
    operation: str,
    category: str,
    provider: str,
    model: str,
    quantity: int,
    unit: str,
    cost_eur: float,
    credits_charged: int,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: int = 0,
) -> AiUsageEvent:
    return _create_usage_event(
        db,
        organization_id=organization_id,
        user_id=user_id,
        operation=operation,
        category=category,
        provider=provider,
        model=model,
        quantity=quantity,
        unit=unit,
        cost_eur=cost_eur,
        credits_charged=credits_charged,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        latency_ms=latency_ms,
    )


def _reserve_credits(
    db: Session,
    *,
    organization_id: uuid.UUID,
    cost_eur: float,
    reference_prefix: str,
    operation: str,
    provider: str = "",
    model: str = "",
    metadata: dict | None = None,
) -> LlmReservation:
    credits = credits_for_cost(cost_eur)
    reservation = LlmReservation(
        organization_id=organization_id,
        reserved_credits=credits,
        cost_eur=cost_eur,
        reference=f"{reference_prefix}:{uuid.uuid4().hex}",
        monthly_used=0,
        pack_used=0,
        provider=provider,
        model=model,
        operation=operation,
        metadata=metadata or {},
    )
    if credits <= 0:
        return reservation
    wallet = get_or_create_wallet(db, organization_id=organization_id)
    monthly_used, pack_used = _debit(wallet, credits)
    reservation.monthly_used = monthly_used
    reservation.pack_used = pack_used
    db.flush()
    return reservation


def reserve_usage_credits(
    db: Session,
    *,
    organization_id: uuid.UUID,
    cost_eur: float,
    operation: str,
    provider: str = "",
    model: str = "",
    metadata: dict | None = None,
) -> LlmReservation:
    return _reserve_credits(
        db,
        organization_id=organization_id,
        cost_eur=cost_eur,
        reference_prefix="usage",
        operation=operation,
        provider=provider,
        model=model,
        metadata=metadata,
    )


def charge_usage(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID | None,
    operation: str,
    category: str,
    provider: str,
    model: str,
    quantity: int,
    unit: str,
    cost_eur: float,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: int = 0,
    reference: str | None = None,
    meta: dict | None = None,
) -> tuple[AiUsageEvent, int]:
    credits = credits_for_cost(cost_eur)
    if credits > 0:
        charge_credits(
            db,
            organization_id=organization_id,
            amount=credits,
            reason=operation,
            kind=f"{category}_charge",
            user_id=user_id,
            cost_eur=cost_eur,
            reference=reference,
            meta=meta,
        )
    event = _create_usage_event(
        db,
        organization_id=organization_id,
        user_id=user_id,
        operation=operation,
        category=category,
        provider=provider,
        model=model,
        quantity=quantity,
        unit=unit,
        cost_eur=cost_eur,
        credits_charged=credits,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        latency_ms=latency_ms,
    )
    return event, credits


def reserve_llm_credits(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID | None,
    operation: str,
    provider: str,
    model: str,
    prompt_tokens_est: int,
    max_tokens: int,
) -> LlmReservation:
    hard_cap = settings.LLM_HARD_MAX_TOKENS
    if hard_cap > 0:
        max_tokens = min(max_tokens, hard_cap)
    cost_eur = estimate_llm_cost_eur(
        provider,
        model,
        prompt_tokens_est=prompt_tokens_est,
        max_tokens=max_tokens,
    )
    return _reserve_credits(
        db,
        organization_id=organization_id,
        cost_eur=cost_eur,
        reference_prefix="llm",
        operation=operation,
        provider=provider,
        model=model,
    )


def release_llm_reservation(db: Session, reservation: LlmReservation) -> None:
    if reservation.reserved_credits <= 0:
        return
    wallet = get_or_create_wallet(
        db, organization_id=reservation.organization_id
    )
    _refund(
        wallet,
        monthly_used=reservation.monthly_used,
        pack_used=reservation.pack_used,
    )
    db.flush()


def settle_llm_reservation(
    db: Session,
    reservation: LlmReservation,
    *,
    actual_cost_eur: float,
    reason: str | None = None,
    user_id: uuid.UUID | None = None,
    meta: dict | None = None,
    kind: str = "llm_charge",
) -> int:
    wallet = get_or_create_wallet(
        db, organization_id=reservation.organization_id
    )
    if reservation.reserved_credits > 0:
        _refund(
            wallet,
            monthly_used=reservation.monthly_used,
            pack_used=reservation.pack_used,
        )
    actual_credits = credits_for_cost(actual_cost_eur)
    charged = min(actual_credits, wallet.balance)
    if charged > 0:
        _debit(wallet, charged)
        db.add(
            CreditTransaction(
                organization_id=reservation.organization_id,
                amount=-charged,
                reason=reason or reservation.operation or "llm_usage",
                created_by=user_id,
                kind=kind,
                cost_eur=actual_cost_eur,
                balance_after=wallet.balance,
                reference=reservation.reference,
                meta=meta,
            )
        )
    db.flush()
    return charged


def ensure_default_packs(db: Session) -> None:
    existing = {
        pack.code
        for pack in db.execute(select(CreditPack)).scalars().all()
    }
    for index, definition in enumerate(DEFAULT_PACKS):
        if definition["code"] in existing:
            continue
        db.add(
            CreditPack(
                code=definition["code"],
                name=definition["name"],
                credits=definition["credits"],
                price_eur=definition["price_eur"],
                currency="EUR",
                is_active=True,
                sort_order=index,
            )
        )
    db.flush()


def list_credit_packs(db: Session) -> list[CreditPack]:
    ensure_default_packs(db)
    return list(
        db.execute(
            select(CreditPack)
            .where(CreditPack.is_active.is_(True))
            .order_by(CreditPack.sort_order, CreditPack.price_eur)
        )
        .scalars()
        .all()
    )


def get_credit_pack(db: Session, code: str) -> CreditPack:
    ensure_default_packs(db)
    pack = db.execute(
        select(CreditPack).where(
            CreditPack.code == code, CreditPack.is_active.is_(True)
        )
    ).scalar_one_or_none()
    if pack is None:
        raise NotFoundError("Pack de crédits introuvable.")
    return pack


def credit_pack_purchase(
    db: Session,
    *,
    organization_id: uuid.UUID,
    pack_code: str,
    payment_reference: str,
    user_id: uuid.UUID | None = None,
) -> bool:
    pack = get_credit_pack(db, pack_code)
    existing = db.execute(
        select(CreditTransaction.id).where(
            CreditTransaction.organization_id == organization_id,
            CreditTransaction.kind == "pack_purchase",
            CreditTransaction.reference == payment_reference,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False
    wallet = get_or_create_wallet(db, organization_id=organization_id)
    wallet.pack_balance += pack.credits
    _sync_balance(wallet)
    db.add(
        CreditTransaction(
            organization_id=organization_id,
            amount=pack.credits,
            reason=f"Achat pack {pack.name}",
            created_by=user_id,
            kind="pack_purchase",
            cost_eur=pack.price_eur,
            balance_after=wallet.balance,
            reference=payment_reference,
            meta={"pack_code": pack.code},
        )
    )
    db.flush()
    return True


def settle_llm_cost(
    db: Session, *, provider: str, model: str, prompt_tokens: int, completion_tokens: int
) -> float:
    return llm_cost_eur(provider, model, prompt_tokens, completion_tokens)
