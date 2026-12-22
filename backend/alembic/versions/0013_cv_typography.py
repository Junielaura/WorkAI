"""CV typography controls.

Revision ID: 0013_cv_typography
Revises: 0012_cv
Create Date: 2026-12-14
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_cv_typography"
down_revision: str | None = "0012_cv"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "resumes",
        sa.Column("font_size", sa.Integer(), nullable=False, server_default="10"),
    )
    op.add_column(
        "resumes",
        sa.Column("line_spacing", sa.Float(), nullable=False, server_default="1.15"),
    )


def downgrade() -> None:
    op.drop_column("resumes", "line_spacing")
    op.drop_column("resumes", "font_size")
