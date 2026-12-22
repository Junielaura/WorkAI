"""CV templates: 12 models, minimal maps to simple.

Revision ID: 0014_cv_templates
Revises: 0013_cv_typography
Create Date: 2026-12-14
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0014_cv_templates"
down_revision: str | None = "0013_cv_typography"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE resumes SET template_key = 'simple' WHERE template_key = 'minimal'")


def downgrade() -> None:
    op.execute("UPDATE resumes SET template_key = 'minimal' WHERE template_key = 'simple'")
