from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Identity, Timestamps


class Result(Identity, Timestamps, Base):
    __tablename__ = "results"
    __table_args__ = (
        UniqueConstraint("attempt_id"),
        CheckConstraint(
            "total_questions > 0 AND correct_count >= 0 AND incorrect_count >= 0 AND unanswered_count >= 0",
            name="counts",
        ),
        CheckConstraint(
            "correct_count + incorrect_count + unanswered_count = total_questions",
            name="count_total",
        ),
        CheckConstraint("accuracy BETWEEN 0 AND 100", name="accuracy"),
        CheckConstraint(
            "max_points > 0 AND earned_points >= 0 AND earned_points <= max_points",
            name="points",
        ),
        CheckConstraint(
            "released_at IS NULL OR released_at >= calculated_at", name="release_time"
        ),
        Index("ix_results_released", "released_at"),
    )
    attempt_id: Mapped[UUID] = mapped_column(
        ForeignKey("attempts.id", ondelete="RESTRICT")
    )
    total_questions: Mapped[int] = mapped_column(Integer)
    correct_count: Mapped[int] = mapped_column(Integer)
    incorrect_count: Mapped[int] = mapped_column(Integer)
    unanswered_count: Mapped[int] = mapped_column(Integer)
    accuracy: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    max_points: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    earned_points: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempt = relationship("Attempt", back_populates="result")
