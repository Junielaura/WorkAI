import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class KnowledgeArticle(TimestampMixin, Base):
    __tablename__ = "knowledge_articles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    updated_by: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )


class Connector(TimestampMixin, Base):
    __tablename__ = "connectors"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    config_encrypted: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # OAuth fields
    oauth_state: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    oauth_code_verifier: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    oauth_access_token_encrypted: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    oauth_refresh_token_encrypted: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    oauth_expires_at: Mapped[int | None] = mapped_column(
        nullable=True
    )
    # Forecast fields
    last_forecast_horizon: Mapped[int | None] = mapped_column(
        nullable=True
    )
    last_forecast_r2: Mapped[float | None] = mapped_column(
        nullable=True
    )
    last_breakpoint_index: Mapped[int | None] = mapped_column(
        nullable=True
    )


class PredictAnalysis(TimestampMixin, Base):
    __tablename__ = "predict_analyses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    values: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    forecast: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    anomaly_indices: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    slope: Mapped[float] = mapped_column(Float, nullable=False)
    intercept: Mapped[float] = mapped_column(Float, nullable=False)
    r2: Mapped[float] = mapped_column(Float, nullable=False)
    trend: Mapped[str] = mapped_column(String(16), nullable=False)
    breakpoint_index: Mapped[int | None] = mapped_column(
        nullable=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )


class PredictAlert(TimestampMixin, Base):
    __tablename__ = "predict_alerts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("predict_analyses.id", ondelete="CASCADE"), nullable=False
    )
    threshold: Mapped[float] = mapped_column(nullable=False, default=0.5)
    triggered: Mapped[bool] = mapped_column(nullable=False, default=False)
    triggered_at: Mapped[datetime | None] = mapped_column(
        nullable=True
    )
