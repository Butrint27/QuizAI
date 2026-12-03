from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Identity, Timestamps


class Attempt(Identity, Timestamps, Base):
    __tablename__ = "attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["quiz_id", "class_id"],
            ["quizzes.id", "quizzes.class_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["enrollment_id", "student_id", "class_id"],
            ["enrollments.id", "enrollments.student_id", "enrollments.class_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("quiz_id", "student_id"),
        UniqueConstraint("id", "quiz_id"),
        CheckConstraint(
            "status IN ('in_progress','submitted','finalized')", name="status"
        ),
        CheckConstraint("deadline_at > started_at", name="deadline"),
        CheckConstraint(
            "submitted_at IS NULL OR submitted_at >= started_at", name="submission_time"
        ),
        CheckConstraint(
            "status = 'in_progress' OR submitted_at IS NOT NULL", name="submission"
        ),
        CheckConstraint(
            "status <> 'finalized' OR finalized_at IS NOT NULL", name="finalization"
        ),
        Index("ix_attempts_student", "student_id"),
        Index("ix_attempts_enrollment", "enrollment_id"),
        Index("ix_attempts_status_deadline", "status", "deadline_at"),
    )
    quiz_id: Mapped[UUID]
    student_id: Mapped[UUID]
    class_id: Mapped[UUID]
    enrollment_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(16), server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    quiz = relationship("Quiz")
    enrollment = relationship("Enrollment", viewonly=True)
    answers: Mapped[list["StudentAnswer"]] = relationship(
        back_populates="attempt", passive_deletes="all"
    )
    result = relationship(
        "Result", back_populates="attempt", uselist=False, passive_deletes="all"
    )


class StudentAnswer(Identity, Timestamps, Base):
    __tablename__ = "student_answers"
    __table_args__ = (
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
        ForeignKeyConstraint(
            ["selected_option_id", "question_id"],
            ["question_options.id", "question_options.question_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("attempt_id", "question_id"),
        CheckConstraint("revision >= 1", name="revision"),
        Index("ix_student_answers_question", "question_id"),
        Index("ix_student_answers_option", "selected_option_id"),
    )
    attempt_id: Mapped[UUID]
    quiz_id: Mapped[UUID]
    question_id: Mapped[UUID]
    selected_option_id: Mapped[UUID | None]
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    attempt: Mapped[Attempt] = relationship(back_populates="answers")
