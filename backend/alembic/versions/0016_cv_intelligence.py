"""CV intelligence models, job description and share token.

Revision ID: 0016_cv_intelligence
Revises: 0015_cover_letters
Create Date: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_cv_intelligence"
down_revision: str | None = "0015_cover_letters"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "resumes",
        sa.Column("job_description", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "resumes",
        sa.Column("share_token", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_resumes_share_token", "resumes", ["share_token"], unique=True
    )

    op.create_table(
        "resume_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_versions_resume_id", "resume_versions", ["resume_id"])
    op.create_index("ix_resume_versions_created_by", "resume_versions", ["created_by"])

    op.create_table(
        "resume_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("section_key", sa.String(length=64), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("resolved", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_comments_resume_id", "resume_comments", ["resume_id"])
    op.create_index("ix_resume_comments_author_id", "resume_comments", ["author_id"])

    op.create_table(
        "resume_collaborators",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resume_id", "user_id", name="uq_resume_collaborator"),
    )
    op.create_index(
        "ix_resume_collaborators_resume_id", "resume_collaborators", ["resume_id"]
    )
    op.create_index(
        "ix_resume_collaborators_user_id", "resume_collaborators", ["user_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_resume_collaborators_user_id", table_name="resume_collaborators")
    op.drop_index("ix_resume_collaborators_resume_id", table_name="resume_collaborators")
    op.drop_table("resume_collaborators")

    op.drop_index("ix_resume_comments_author_id", table_name="resume_comments")
    op.drop_index("ix_resume_comments_resume_id", table_name="resume_comments")
    op.drop_table("resume_comments")

    op.drop_index("ix_resume_versions_created_by", table_name="resume_versions")
    op.drop_index("ix_resume_versions_resume_id", table_name="resume_versions")
    op.drop_table("resume_versions")

    op.drop_index("ix_resumes_share_token", table_name="resumes")
    op.drop_column("resumes", "share_token")
    op.drop_column("resumes", "job_description")
