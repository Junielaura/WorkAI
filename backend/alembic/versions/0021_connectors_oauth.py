"""Add encrypted config and OAuth fields to connectors.

Revision ID: 0021_connectors_oauth
Revises: 0020_marketplace
Create Date: 2026-12-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021_connectors_oauth"
down_revision: str | None = "0020_marketplace"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "connectors",
        sa.Column(
            "config_encrypted",
            sa.Text(),
            nullable=True,
        ),
    )
    op.add_column(
        "connectors",
        sa.Column(
            "oauth_state",
            sa.String(length=255),
            nullable=True,
        ),
    )
    op.add_column(
        "connectors",
        sa.Column(
            "oauth_code_verifier",
            sa.String(length=255),
            nullable=True,
        ),
    )
    op.add_column(
        "connectors",
        sa.Column(
            "oauth_access_token_encrypted",
            sa.Text(),
            nullable=True,
        ),
    )
    op.add_column(
        "connectors",
        sa.Column(
            "oauth_refresh_token_encrypted",
            sa.Text(),
            nullable=True,
        ),
    )
    op.add_column(
        "connectors",
        sa.Column(
            "oauth_expires_at",
            sa.Integer(),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("connectors", "oauth_expires_at")
    op.drop_column("connectors", "oauth_refresh_token_encrypted")
    op.drop_column("connectors", "oauth_access_token_encrypted")
    op.drop_column("connectors", "oauth_code_verifier")
    op.drop_column("connectors", "oauth_state")
    op.drop_column("connectors", "config_encrypted")