from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Identity, Timestamps


class GenerationJob(Identity, Timestamps, Base):
    __tablename__ = "ai_generation_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','running','completed','failed','cancelled')",
            name="status",
        ),
        CheckConstraint(
            "retry_count BETWEEN 0 AND 3 AND draft_revision >= 0", name="retry_revision"
        ),
        CheckConstraint(
            "status <> 'running' OR (worker_id IS NOT NULL AND lease_expires_at IS NOT NULL AND started_at IS NOT NULL)",
            name="lease",
        ),
        Index(
            "ix_ai_generation_jobs_claim", "status", "lease_expires_at", "created_at"
        ),
        Index("ix_ai_generation_jobs_quiz", "quiz_id"),
        Index("ix_ai_generation_jobs_teacher", "requested_by_id"),
        Index(
            "uq_ai_generation_jobs_live_quiz",
            "quiz_id",
            unique=True,
            postgresql_where=text("status IN ('pending','running')"),
        ),
    )
    quiz_id: Mapped[UUID] = mapped_column(ForeignKey("quizzes.id", ondelete="RESTRICT"))
    requested_by_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    configuration: Mapped[dict] = mapped_column(JSONB)
    model_name: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    retry_count: Mapped[int] = mapped_column(Integer, server_default="0")
    draft_revision: Mapped[int] = mapped_column(Integer)
    worker_id: Mapped[str | None] = mapped_column(String(100))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_code: Mapped[str | None] = mapped_column(String(80))
    quiz = relationship("Quiz")
