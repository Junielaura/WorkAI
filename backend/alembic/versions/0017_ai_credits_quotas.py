"""AI credits buckets, ledger metadata, usage metering fields and credit packs.

Revision ID: 0017_ai_credits_quotas
Revises: 0016_cv_intelligence
Create Date: 2026-12-23
"""
from collections.abc import Sequence
from datetime import UTC, datetime
import uuid

import sqlalchemy as sa
from alembic import op

revision: str = "0017_ai_credits_quotas"
down_revision: str | None = "0016_cv_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "credit_wallets",
        sa.Column(
            "monthly_balance", sa.Integer(), nullable=False, server_default="0"
        ),
    )
    op.add_column(
        "credit_wallets",
        sa.Column("pack_balance", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "credit_wallets",
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE credit_wallets SET monthly_balance = balance, "
        "period_start = CURRENT_TIMESTAMP"
    )

    op.add_column(
        "credit_transactions",
        sa.Column(
            "kind", sa.String(length=32), nullable=False, server_default="manual_consume"
        ),
    )
    op.add_column(
        "credit_transactions",
        sa.Column("cost_eur", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "credit_transactions",
        sa.Column("balance_after", sa.Integer(), nullable=True),
    )
    op.add_column(
        "credit_transactions",
        sa.Column("reference", sa.String(length=160), nullable=True),
    )
    op.add_column(
        "credit_transactions",
        sa.Column("meta", sa.JSON(), nullable=True),
    )
    op.create_index(
        "ix_credit_transactions_reference",
        "credit_transactions",
        ["reference"],
    )

    op.add_column(
        "ai_usage_events",
        sa.Column("category", sa.String(length=32), nullable=False, server_default="llm"),
    )
    op.add_column(
        "ai_usage_events",
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "ai_usage_events",
        sa.Column("unit", sa.String(length=32), nullable=False, server_default="tokens"),
    )
    op.add_column(
        "ai_usage_events",
        sa.Column("credits_charged", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "credit_packs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("price_eur", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="EUR"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_credit_packs_code", "credit_packs", ["code"], unique=True)

    packs = sa.table(
        "credit_packs",
        sa.column("id", sa.Uuid()),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("credits", sa.Integer()),
        sa.column("price_eur", sa.Float()),
        sa.column("currency", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("sort_order", sa.Integer()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    now = datetime.now(UTC)
    op.bulk_insert(
        packs,
        [
            {
                "id": uuid.uuid4(),
                "code": "starter",
                "name": "Pack Starter",
                "credits": 5000,
                "price_eur": 49.0,
                "currency": "EUR",
                "is_active": True,
                "sort_order": 0,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid.uuid4(),
                "code": "pro",
                "name": "Pack Pro",
                "credits": 15000,
                "price_eur": 129.0,
                "currency": "EUR",
                "is_active": True,
                "sort_order": 1,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid.uuid4(),
                "code": "scale",
                "name": "Pack Scale",
                "credits": 50000,
                "price_eur": 399.0,
                "currency": "EUR",
                "is_active": True,
                "sort_order": 2,
                "created_at": now,
                "updated_at": now,
            },
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_credit_packs_code", table_name="credit_packs")
    op.drop_table("credit_packs")

    op.drop_column("ai_usage_events", "credits_charged")
    op.drop_column("ai_usage_events", "unit")
    op.drop_column("ai_usage_events", "quantity")
    op.drop_column("ai_usage_events", "category")

    op.drop_index("ix_credit_transactions_reference", table_name="credit_transactions")
    op.drop_column("credit_transactions", "meta")
    op.drop_column("credit_transactions", "reference")
    op.drop_column("credit_transactions", "balance_after")
    op.drop_column("credit_transactions", "cost_eur")
    op.drop_column("credit_transactions", "kind")

    op.drop_column("credit_wallets", "period_start")
    op.drop_column("credit_wallets", "pack_balance")
    op.drop_column("credit_wallets", "monthly_balance")
