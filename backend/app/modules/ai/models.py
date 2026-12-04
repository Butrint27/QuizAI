from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Identity, Timestamps


class GenerationJob(Identity, Timestamps, Base):
    __tablename__ = "ai_generation_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','loading','generating','validating','completed','failed','cancelled')",
            name="status",
        ),
        CheckConstraint("attempts BETWEEN 0 AND 3", name="attempts"),
    )
    quiz_id: Mapped[UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="RESTRICT"), index=True
    )
    question_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(16), server_default="queued")
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    completed_count: Mapped[int] = mapped_column(Integer, server_default="0")
    target_count: Mapped[int] = mapped_column(Integer)
    quiz_revision: Mapped[int] = mapped_column(Integer)
    failure_code: Mapped[str | None] = mapped_column(String(80))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    configuration: Mapped[dict] = mapped_column(JSONB)
