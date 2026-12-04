from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Identity, Timestamps


class Attempt(Identity, Timestamps, Base):
    __tablename__ = "attempts"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id"),
        UniqueConstraint("id", "quiz_id"),
        ForeignKeyConstraint(
            ["session_id", "quiz_id"],
            ["quiz_sessions.id", "quiz_sessions.quiz_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["participant_id", "student_id", "session_id"],
            [
                "session_participants.id",
                "session_participants.student_id",
                "session_participants.session_id",
            ],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('in_progress','submitted','finalized')", name="status"
        ),
        CheckConstraint("deadline_at > started_at", name="deadline"),
        CheckConstraint(
            "status = 'in_progress' OR (submitted_at IS NOT NULL AND earned_points IS NOT NULL AND percentage IS NOT NULL AND letter_grade IS NOT NULL AND correct_count IS NOT NULL AND incorrect_count IS NOT NULL AND unanswered_count IS NOT NULL)",
            name="result",
        ),
        CheckConstraint(
            "earned_points >= 0 AND earned_points <= max_points", name="points"
        ),
        CheckConstraint("percentage BETWEEN 0 AND 100", name="percentage"),
        CheckConstraint(
            "correct_count >= 0 AND incorrect_count >= 0 AND unanswered_count >= 0",
            name="counts",
        ),
        CheckConstraint(
            "status='in_progress' OR (max_points IS NOT NULL AND max_points > 0 AND grade_points IS NOT NULL AND grade_points BETWEEN 0 AND 4 AND correct_count+incorrect_count+unanswered_count>0)",
            name="complete_result",
        ),
    )
    session_id: Mapped[UUID]
    quiz_id: Mapped[UUID]
    student_id: Mapped[UUID]
    participant_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(16), server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    correct_count: Mapped[int | None] = mapped_column(Integer)
    incorrect_count: Mapped[int | None] = mapped_column(Integer)
    unanswered_count: Mapped[int | None] = mapped_column(Integer)
    earned_points: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    max_points: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    percentage: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    letter_grade: Mapped[str | None] = mapped_column(String(10))
    grade_points: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))


class Answer(Identity, Timestamps, Base):
    __tablename__ = "answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id"),
        ForeignKeyConstraint(
            ["attempt_id", "quiz_id"],
            ["attempts.id", "attempts.quiz_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["question_id", "quiz_id"],
            ["questions.id", "questions.quiz_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "option_id IS NULL OR option_id IN ('A','B','C','D')", name="option_id"
        ),
        CheckConstraint("revision >= 1", name="revision"),
    )
    attempt_id: Mapped[UUID]
    quiz_id: Mapped[UUID]
    question_id: Mapped[UUID]
    option_id: Mapped[str | None] = mapped_column(String(1))
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
