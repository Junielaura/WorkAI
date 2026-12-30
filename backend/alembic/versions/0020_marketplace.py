"""Persistent marketplace listings, moderation and installations.

Revision ID: 0020_marketplace
Revises: 0019_admin_plans_snapshots
Create Date: 2026-12-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_marketplace"
down_revision: str | None = "0019_admin_plans_snapshots"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_platform_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_table(
        "marketplace_listings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("steps", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("previous_version_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["previous_version_id"], ["marketplace_listings.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_marketplace_listings_organization_id",
        "marketplace_listings",
        ["organization_id"],
    )
    op.create_index(
        "ix_marketplace_listings_created_by",
        "marketplace_listings",
        ["created_by"],
    )
    op.create_index(
        "ix_marketplace_listings_updated_by",
        "marketplace_listings",
        ["updated_by"],
    )
    op.create_index(
        "ix_marketplace_listings_category",
        "marketplace_listings",
        ["category"],
    )
    op.create_index(
        "ix_marketplace_listings_status",
        "marketplace_listings",
        ["status"],
    )
    op.create_index(
        "ix_marketplace_listings_reviewed_by",
        "marketplace_listings",
        ["reviewed_by"],
    )
    op.create_index(
        "ix_marketplace_listings_published_at",
        "marketplace_listings",
        ["published_at"],
    )
    op.create_table(
        "marketplace_installations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("listing_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("installed_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["listing_id"], ["marketplace_listings.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["installed_by"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "listing_id",
            name="uq_marketplace_installation_org_listing",
        ),
    )
    op.create_index(
        "ix_marketplace_installations_organization_id",
        "marketplace_installations",
        ["organization_id"],
    )
    op.create_index(
        "ix_marketplace_installations_listing_id",
        "marketplace_installations",
        ["listing_id"],
    )
    op.create_index(
        "ix_marketplace_installations_workflow_id",
        "marketplace_installations",
        ["workflow_id"],
    )
    op.create_index(
        "ix_marketplace_installations_installed_by",
        "marketplace_installations",
        ["installed_by"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_marketplace_installations_installed_by",
        table_name="marketplace_installations",
    )
    op.drop_index(
        "ix_marketplace_installations_workflow_id",
        table_name="marketplace_installations",
    )
    op.drop_index(
        "ix_marketplace_installations_listing_id",
        table_name="marketplace_installations",
    )
    op.drop_index(
        "ix_marketplace_installations_organization_id",
        table_name="marketplace_installations",
    )
    op.drop_table("marketplace_installations")
    op.drop_index(
        "ix_marketplace_listings_published_at", table_name="marketplace_listings"
    )
    op.drop_index(
        "ix_marketplace_listings_reviewed_by", table_name="marketplace_listings"
    )
    op.drop_index("ix_marketplace_listings_status", table_name="marketplace_listings")
    op.drop_index(
        "ix_marketplace_listings_category", table_name="marketplace_listings"
    )
    op.drop_index(
        "ix_marketplace_listings_updated_by", table_name="marketplace_listings"
    )
    op.drop_index(
        "ix_marketplace_listings_created_by", table_name="marketplace_listings"
    )
    op.drop_index(
        "ix_marketplace_listings_organization_id", table_name="marketplace_listings"
    )
    op.drop_table("marketplace_listings")
    op.drop_column("users", "is_platform_admin")
