"""Admin plan customization and non-retroactive subscription snapshots.

Revision ID: 0019_admin_plans_snapshots
Revises: 0018_billing_payments
Create Date: 2026-12-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019_admin_plans_snapshots"
down_revision: str | None = "0018_billing_payments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "plans",
        sa.Column(
            "is_customized",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "subscriptions",
        sa.Column("plan_snapshot", sa.JSON(), nullable=True),
    )

    connection = op.get_bind()
    plan_rows = connection.execute(
        sa.text(
            "SELECT id, code, name, description, price_monthly, currency "
            "FROM plans"
        )
    ).mappings().all()
    feature_rows = connection.execute(
        sa.text(
            "SELECT plan_id, key, label, limit_value, unit, sort_order "
            "FROM plan_features ORDER BY sort_order"
        )
    ).mappings().all()
    features_by_plan: dict = {}
    for row in feature_rows:
        features_by_plan.setdefault(row["plan_id"], []).append(
            {
                "key": row["key"],
                "label": row["label"],
                "limit_value": row["limit_value"],
                "unit": row["unit"],
                "sort_order": row["sort_order"],
            }
        )
    snapshots = {
        row["id"]: {
            "id": str(row["id"]),
            "code": row["code"],
            "name": row["name"],
            "description": row["description"],
            "price_monthly": row["price_monthly"],
            "currency": row["currency"],
            "features": features_by_plan.get(row["id"], []),
        }
        for row in plan_rows
    }

    subscriptions_table = sa.table(
        "subscriptions",
        sa.column("id", sa.Uuid()),
        sa.column("plan_id", sa.Uuid()),
        sa.column("plan_snapshot", sa.JSON()),
    )
    subscription_rows = connection.execute(
        sa.text("SELECT id, plan_id FROM subscriptions")
    ).mappings().all()
    for row in subscription_rows:
        snapshot = snapshots.get(row["plan_id"])
        if snapshot is not None:
            connection.execute(
                subscriptions_table.update()
                .where(subscriptions_table.c.id == row["id"])
                .values(plan_snapshot=snapshot)
            )


def downgrade() -> None:
    op.drop_column("subscriptions", "plan_snapshot")
    op.drop_column("plans", "is_customized")
