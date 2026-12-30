import csv
import io
import json
import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.modules.admin.schemas import (
    AdminInvoiceOut,
    AdminPlanCreate,
    AdminPlanOut,
    AdminPlanUpdate,
    AuditLogOut,
)
from app.modules.audit import service as audit_service
from app.modules.audit.models import AuditLog
from app.modules.billing import service as billing_service
from app.modules.billing.models import Invoice, Payment, Plan, PlanFeature, Subscription
from app.modules.users.models import User


def _plan_out(plan: Plan, subscriber_count: int) -> AdminPlanOut:
    return AdminPlanOut(
        **billing_service.plan_snapshot(plan),
        is_public=plan.is_public,
        is_active=plan.is_active,
        sort_order=plan.sort_order,
        is_customized=plan.is_customized,
        subscriber_count=subscriber_count,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


def _subscriber_count(db: Session, plan_id: uuid.UUID) -> int:
    return int(
        db.execute(
            select(func.count())
            .select_from(Subscription)
            .where(Subscription.plan_id == plan_id)
        ).scalar_one()
    )


def _features(payload_features: list[Any]) -> list[PlanFeature]:
    return [
        PlanFeature(
            key=feature.key,
            label=feature.label,
            limit_value=feature.limit_value,
            unit=feature.unit,
            sort_order=feature.sort_order,
        )
        for feature in payload_features
    ]


def list_plans(db: Session) -> list[AdminPlanOut]:
    billing_service.ensure_default_plans(db)
    plans = list(
        db.execute(select(Plan).order_by(Plan.sort_order, Plan.name)).scalars().all()
    )
    return [_plan_out(plan, _subscriber_count(db, plan.id)) for plan in plans]


def create_plan(
    db: Session,
    *,
    payload: AdminPlanCreate,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> AdminPlanOut:
    billing_service.ensure_default_plans(db)
    existing = db.execute(select(Plan).where(Plan.code == payload.code)).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Ce code d'offre existe déjà.")
    plan = Plan(
        code=payload.code,
        name=payload.name,
        description=payload.description,
        price_monthly=payload.price_monthly,
        currency=payload.currency,
        is_public=payload.is_public,
        is_active=payload.is_active,
        sort_order=payload.sort_order,
        is_customized=True,
        features=_features(payload.features),
    )
    db.add(plan)
    db.flush()
    audit_service.record(
        db,
        action="admin.plan.create",
        resource_type="plan",
        resource_id=str(plan.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={"code": plan.code, "name": plan.name},
    )
    db.flush()
    return _plan_out(plan, 0)


def update_plan(
    db: Session,
    *,
    plan_id: uuid.UUID,
    payload: AdminPlanUpdate,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> AdminPlanOut:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise NotFoundError("Offre introuvable.")
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return _plan_out(plan, _subscriber_count(db, plan.id))

    if "code" in updates and updates["code"] != plan.code:
        duplicate = db.execute(
            select(Plan).where(Plan.code == updates["code"], Plan.id != plan.id)
        ).scalar_one_or_none()
        if duplicate is not None:
            raise ConflictError("Ce code d'offre existe déjà.")

    # Capture the current definition for existing subscribers before changing it.
    subscriptions = db.execute(
        select(Subscription).where(Subscription.plan_id == plan.id)
    ).scalars().all()
    for subscription in subscriptions:
        billing_service.snapshot_subscription(subscription)

    if "features" in updates:
        plan.features.clear()
        plan.features.extend(_features(payload.features or []))
    for field in (
        "code",
        "name",
        "description",
        "price_monthly",
        "currency",
        "is_public",
        "is_active",
        "sort_order",
    ):
        if field in updates:
            setattr(plan, field, updates[field])
    plan.is_customized = True
    db.flush()
    audit_service.record(
        db,
        action="admin.plan.update",
        resource_type="plan",
        resource_id=str(plan.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={"code": plan.code, "fields": sorted(updates.keys())},
    )
    db.flush()
    return _plan_out(plan, _subscriber_count(db, plan.id))


def get_current_subscription(db: Session, organization_id: uuid.UUID) -> Subscription:
    subscription = billing_service.get_subscription(db, organization_id)
    if subscription is None:
        raise NotFoundError("Aucun abonnement pour cette organisation.")
    return subscription


def assign_subscription_plan(
    db: Session,
    *,
    organization_id: uuid.UUID,
    plan_code: str,
    actor_id: uuid.UUID,
) -> Subscription:
    plan = billing_service.get_plan_by_code(db, plan_code)
    if plan is None:
        raise NotFoundError("Offre introuvable.")
    if not plan.is_active:
        raise AppError("Cette offre est inactive.")
    subscription = billing_service.get_subscription(db, organization_id)
    previous_code = subscription.plan.code if subscription is not None else None
    if subscription is None:
        subscription = billing_service.assign_plan(
            db, organization_id=organization_id, plan_code=plan_code
        )
        billing_service.snapshot_subscription(subscription)
    else:
        billing_service.apply_plan(db, subscription, plan)
    audit_service.record(
        db,
        action="admin.subscription.assign",
        resource_type="subscription",
        resource_id=str(subscription.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={
            "previous_plan_code": previous_code,
            "plan_code": plan.code,
            "plan_name": plan.name,
        },
    )
    db.flush()
    return subscription


def _audit_filters(
    *,
    organization_id: uuid.UUID,
    action: str | None,
    resource_type: str | None,
    result: str | None,
    actor_id: uuid.UUID | None,
    q: str | None,
    date_from: date | None,
    date_to: date | None,
) -> list[Any]:
    filters: list[Any] = [AuditLog.organization_id == organization_id]
    if action:
        filters.append(AuditLog.action == action.strip())
    if resource_type:
        filters.append(AuditLog.resource_type == resource_type.strip())
    if result:
        filters.append(AuditLog.result == result.strip())
    if actor_id:
        filters.append(AuditLog.actor_id == actor_id)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                AuditLog.action.ilike(pattern),
                AuditLog.resource_type.ilike(pattern),
                AuditLog.resource_id.ilike(pattern),
                User.email.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )
    if date_from:
        filters.append(
            AuditLog.created_at >= datetime.combine(date_from, time.min, tzinfo=UTC)
        )
    if date_to:
        end = datetime.combine(date_to, time.min, tzinfo=UTC) + timedelta(days=1)
        filters.append(AuditLog.created_at < end)
    return filters


def _audit_out(entry: AuditLog, user: User | None) -> AuditLogOut:
    return AuditLogOut(
        id=entry.id,
        organization_id=entry.organization_id,
        actor_id=entry.actor_id,
        actor_email=user.email if user is not None else None,
        actor_name=user.full_name if user is not None else None,
        action=entry.action,
        resource_type=entry.resource_type,
        resource_id=entry.resource_id,
        result=entry.result,
        meta=entry.meta or {},
        created_at=entry.created_at,
    )


def list_audit_logs(
    db: Session,
    *,
    organization_id: uuid.UUID,
    limit: int,
    offset: int,
    action: str | None = None,
    resource_type: str | None = None,
    result: str | None = None,
    actor_id: uuid.UUID | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[list[AuditLogOut], int]:
    filters = _audit_filters(
        organization_id=organization_id,
        action=action,
        resource_type=resource_type,
        result=result,
        actor_id=actor_id,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    total = int(
        db.execute(
            select(func.count(AuditLog.id))
            .select_from(AuditLog)
            .outerjoin(User, User.id == AuditLog.actor_id)
            .where(*filters)
        ).scalar_one()
    )
    rows = db.execute(
        select(AuditLog, User)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(*filters)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_audit_out(entry, user) for entry, user in rows], total


def list_audit_logs_for_export(
    db: Session,
    *,
    organization_id: uuid.UUID,
    action: str | None = None,
    resource_type: str | None = None,
    result: str | None = None,
    actor_id: uuid.UUID | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[AuditLogOut]:
    filters = _audit_filters(
        organization_id=organization_id,
        action=action,
        resource_type=resource_type,
        result=result,
        actor_id=actor_id,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    rows = db.execute(
        select(AuditLog, User)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(*filters)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    ).all()
    return [_audit_out(entry, user) for entry, user in rows]


def _iso(value: datetime | None) -> str:
    return value.isoformat() if value is not None else ""


def audit_logs_csv(items: list[AuditLogOut]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "created_at",
            "action",
            "resource_type",
            "resource_id",
            "result",
            "actor_email",
            "actor_name",
            "organization_id",
            "meta",
        ]
    )
    for item in items:
        writer.writerow(
            [
                str(item.id),
                _iso(item.created_at),
                item.action,
                item.resource_type,
                item.resource_id or "",
                item.result,
                item.actor_email or "",
                item.actor_name or "",
                str(item.organization_id) if item.organization_id else "",
                json.dumps(item.meta, ensure_ascii=False, default=str),
            ]
        )
    return buffer.getvalue()


def _invoice_filters(
    *,
    organization_id: uuid.UUID,
    status: str | None,
    q: str | None,
    date_from: date | None,
    date_to: date | None,
) -> list[Any]:
    filters: list[Any] = [Invoice.organization_id == organization_id]
    if status:
        filters.append(Invoice.status == status.strip())
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                Invoice.number.ilike(pattern),
                Invoice.description.ilike(pattern),
                Invoice.provider.ilike(pattern),
                Payment.reference.ilike(pattern),
                Payment.plan_code.ilike(pattern),
            )
        )
    if date_from:
        filters.append(
            Invoice.issued_at >= datetime.combine(date_from, time.min, tzinfo=UTC)
        )
    if date_to:
        end = datetime.combine(date_to, time.min, tzinfo=UTC) + timedelta(days=1)
        filters.append(Invoice.issued_at < end)
    return filters


def _invoice_out(invoice: Invoice, payment: Payment) -> AdminInvoiceOut:
    return AdminInvoiceOut(
        id=invoice.id,
        organization_id=invoice.organization_id,
        payment_id=invoice.payment_id,
        provider=invoice.provider,
        number=invoice.number,
        provider_invoice_id=invoice.provider_invoice_id,
        status=invoice.status,
        amount_cents=invoice.amount_cents,
        currency=invoice.currency,
        description=invoice.description,
        issued_at=invoice.issued_at,
        paid_at=invoice.paid_at,
        meta=invoice.meta,
        created_at=invoice.created_at,
        payment_reference=payment.reference,
        payment_kind=payment.kind,
        payment_status=payment.status,
        plan_code=payment.plan_code,
        pack_code=payment.pack_code,
    )


def list_invoices(
    db: Session,
    *,
    organization_id: uuid.UUID,
    limit: int,
    offset: int,
    status: str | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[list[AdminInvoiceOut], int]:
    filters = _invoice_filters(
        organization_id=organization_id,
        status=status,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    total = int(
        db.execute(
            select(func.count(Invoice.id))
            .select_from(Invoice)
            .join(Payment, Payment.id == Invoice.payment_id)
            .where(*filters)
        ).scalar_one()
    )
    rows = db.execute(
        select(Invoice, Payment)
        .join(Payment, Payment.id == Invoice.payment_id)
        .where(*filters)
        .order_by(Invoice.issued_at.desc(), Invoice.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_invoice_out(invoice, payment) for invoice, payment in rows], total


def list_invoices_for_export(
    db: Session,
    *,
    organization_id: uuid.UUID,
    status: str | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[AdminInvoiceOut]:
    filters = _invoice_filters(
        organization_id=organization_id,
        status=status,
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    rows = db.execute(
        select(Invoice, Payment)
        .join(Payment, Payment.id == Invoice.payment_id)
        .where(*filters)
        .order_by(Invoice.issued_at.desc(), Invoice.created_at.desc())
    ).all()
    return [_invoice_out(invoice, payment) for invoice, payment in rows]


def get_invoice(
    db: Session, *, organization_id: uuid.UUID, invoice_id: uuid.UUID
) -> AdminInvoiceOut:
    row = db.execute(
        select(Invoice, Payment)
        .join(Payment, Payment.id == Invoice.payment_id)
        .where(
            Invoice.organization_id == organization_id,
            Invoice.id == invoice_id,
        )
    ).first()
    if row is None:
        raise NotFoundError("Facture introuvable.")
    return _invoice_out(row[0], row[1])


_INVOICE_COLUMNS = [
    "id",
    "number",
    "status",
    "amount_cents",
    "currency",
    "description",
    "provider",
    "issued_at",
    "paid_at",
    "payment_reference",
    "payment_kind",
    "plan_code",
    "pack_code",
    "organization_id",
]


def invoices_csv(items: list[AdminInvoiceOut]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([*_INVOICE_COLUMNS, "meta"])
    for item in items:
        writer.writerow(
            [
                str(item.id),
                item.number,
                item.status,
                item.amount_cents,
                item.currency,
                item.description or "",
                item.provider,
                _iso(item.issued_at),
                _iso(item.paid_at),
                item.payment_reference or "",
                item.payment_kind or "",
                item.plan_code or "",
                item.pack_code or "",
                str(item.organization_id),
                json.dumps(item.meta or {}, ensure_ascii=False, default=str),
            ]
        )
    return buffer.getvalue()


