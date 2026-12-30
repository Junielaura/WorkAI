"""Persist deterministic forecast analyses and alerts.

Revision ID: 0022_forecast_models
Revises: 0021_connectors_oauth
"""

import uuid

import sqlalchemy as sa
from alembic import op

revision = "0022_forecast_models"
down_revision = "0021_connectors_oauth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "predict_analyses",
        sa.Column("id", sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("values", sa.JSON(), nullable=False),
        sa.Column("forecast", sa.JSON(), nullable=False),
        sa.Column("anomaly_indices", sa.JSON(), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("slope", sa.Float(), nullable=False),
        sa.Column("intercept", sa.Float(), nullable=False),
        sa.Column("r2", sa.Float(), nullable=False),
        sa.Column("trend", sa.String(length=16), nullable=False),
        sa.Column("breakpoint_index", sa.Integer(), nullable=True),
        sa.Column(
            "created_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_predict_analyses_organization_id",
        "predict_analyses",
        ["organization_id"],
    )
    op.create_table(
        "predict_alerts",
        sa.Column("id", sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "analysis_id",
            sa.Uuid(),
            sa.ForeignKey("predict_analyses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("threshold", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("triggered", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_predict_alerts_organization_id",
        "predict_alerts",
        ["organization_id"],
    )


def downgrade() -> None:
    op.drop_table("predict_alerts")
    op.drop_index("ix_predict_analyses_organization_id", table_name="predict_analyses")
    op.drop_table("predict_analyses")
