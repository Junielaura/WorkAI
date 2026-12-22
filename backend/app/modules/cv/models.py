import uuid
from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Resume(TimestampMixin, Base):
    """A personal CV owned by a single user.

    Visibility is intentionally limited to ``user_id``: an organization id is
    stored for audit context only and never grants access.
    """

    __tablename__ = "resumes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="Mon CV")
    template_key: Mapped[str] = mapped_column(String(32), nullable=False, default="classic")
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#2563EB")
    font_family: Mapped[str] = mapped_column(String(32), nullable=False, default="helvetica")
    font_size: Mapped[int] = mapped_column(nullable=False, default=10)
    line_spacing: Mapped[float] = mapped_column(nullable=False, default=1.15)
    language: Mapped[str] = mapped_column(String(5), nullable=False, default="fr")
    photo_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    job_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    share_token: Mapped[str | None] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )


class ResumeVersion(TimestampMixin, Base):
    __tablename__ = "resume_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    resume_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class ResumeComment(TimestampMixin, Base):
    __tablename__ = "resume_comments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    resume_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ResumeCollaborator(TimestampMixin, Base):
    __tablename__ = "resume_collaborators"
    __table_args__ = (
        UniqueConstraint("resume_id", "user_id", name="uq_resume_collaborator"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    resume_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="editor")


class CoverLetter(TimestampMixin, Base):
    """A personal cover letter owned by a single user (same pattern as Resume)."""

    __tablename__ = "cover_letters"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Lettre de motivation"
    )
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    recipient_company: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    recipient_address: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    job_title: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    template_key: Mapped[str] = mapped_column(String(32), nullable=False, default="classic")
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#2563EB")
    font_family: Mapped[str] = mapped_column(String(32), nullable=False, default="helvetica")
    font_size: Mapped[int] = mapped_column(nullable=False, default=10)
    line_spacing: Mapped[float] = mapped_column(nullable=False, default=1.15)
    language: Mapped[str] = mapped_column(String(5), nullable=False, default="fr")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
