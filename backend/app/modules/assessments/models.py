from datetime import datetime
from decimal import Decimal
from typing import ClassVar
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Identity, Timestamps


class Quiz(Identity, Timestamps, Base):
    __tablename__ = "quizzes"
    __table_args__ = (
        CheckConstraint(
            "assessment_type IN ('practice','quiz','test','midterm','final')",
            name="type",
        ),
        CheckConstraint(
            "difficulty IN ('easy','medium','hard','mixed')", name="difficulty"
        ),
        CheckConstraint("question_count BETWEEN 1 AND 30", name="question_count"),
        CheckConstraint("max_points > 0 AND max_points <= 10000", name="points"),
        CheckConstraint("duration_minutes BETWEEN 1 AND 1440", name="duration"),
        CheckConstraint(
            "status IN ('draft','review','published','archived')", name="status"
        ),
    )
    assignment_id: Mapped[UUID] = mapped_column(
        ForeignKey("teaching_assignments.id", ondelete="RESTRICT"), index=True
    )
    grading_scale_id: Mapped[UUID] = mapped_column(
        ForeignKey("grading_scales.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, server_default="")
    assessment_type: Mapped[str] = mapped_column(String(16), server_default="quiz")
    difficulty: Mapped[str] = mapped_column(String(16), server_default="mixed")
    question_count: Mapped[int] = mapped_column(Integer)
    max_points: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    duration_minutes: Mapped[int] = mapped_column(Integer, server_default="20")
    status: Mapped[str] = mapped_column(String(16), server_default="draft")
    revision: Mapped[int] = mapped_column(Integer, server_default="0")


class QuizTopic(Identity, Timestamps, Base):
    __tablename__ = "quiz_topics"
    __table_args__ = (
        UniqueConstraint("id", "quiz_id"),
        ForeignKeyConstraint(
            ["topic_id", "chapter_id"],
            ["learning_topics.id", "learning_topics.chapter_id"],
            ondelete="RESTRICT",
        ),
        Index(
            "uq_quiz_topic",
            "quiz_id",
            "topic_id",
            unique=True,
            postgresql_where=sql_text("topic_id IS NOT NULL"),
        ),
        Index(
            "uq_quiz_chapter",
            "quiz_id",
            "chapter_id",
            unique=True,
            postgresql_where=sql_text("topic_id IS NULL"),
        ),
    )
    quiz_id: Mapped[UUID] = mapped_column(ForeignKey("quizzes.id", ondelete="RESTRICT"))
    chapter_id: Mapped[UUID] = mapped_column(
        ForeignKey("chapters.id", ondelete="RESTRICT")
    )
    topic_id: Mapped[UUID | None]
    chapter_title: Mapped[str] = mapped_column(String(255))
    topic_title: Mapped[str | None] = mapped_column(String(255))


class Question(Identity, Timestamps, Base):
    __tablename__ = "questions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["scope_id", "quiz_id"],
            ["quiz_topics.id", "quiz_topics.quiz_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("quiz_id", "position"),
        UniqueConstraint("id", "quiz_id"),
        Index(
            "uq_question_stem", "quiz_id", sql_text("lower(btrim(text))"), unique=True
        ),
        CheckConstraint("quizai_valid_options(options)", name="four_options"),
        CheckConstraint("correct_option IN ('A','B','C','D')", name="correct_option"),
        CheckConstraint(
            "length(btrim(text)) > 0 AND length(btrim(explanation)) > 0", name="content"
        ),
        CheckConstraint("difficulty IN ('easy','medium','hard')", name="difficulty"),
    )
    quiz_id: Mapped[UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="RESTRICT"), index=True
    )
    scope_id: Mapped[UUID]
    text: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSONB)
    correct_option: Mapped[str] = mapped_column(String(1))
    explanation: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(16))
    position: Mapped[int] = mapped_column(Integer)
    approved: Mapped[bool] = mapped_column(Boolean, server_default=sql_text("false"))


class QuizSession(Identity, Timestamps, Base):
    __tablename__ = "quiz_sessions"
    __table_args__ = (
        UniqueConstraint("id", "quiz_id"),
        CheckConstraint("closes_at > opens_at", name="schedule"),
        CheckConstraint(
            "max_points > 0 AND max_points <= 10000", name="positive_points"
        ),
        CheckConstraint(
            "status IN ('scheduled','closed','cancelled','archived')", name="status"
        ),
        CheckConstraint("quizai_valid_scale(grading_policy)", name="grading_policy"),
        Index("ix_sessions_deadline", "status", "closes_at"),
    )
    quiz_id: Mapped[UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="RESTRICT"), index=True
    )
    source_session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("quiz_sessions.id", ondelete="RESTRICT")
    )
    request_id: Mapped[UUID] = mapped_column(unique=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), server_default="scheduled")
    counts_for_credit: Mapped[bool] = mapped_column(
        Boolean, server_default=sql_text("true")
    )
    grading_policy: Mapped[list] = mapped_column(JSONB)
    max_points: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    __mapper_args__: ClassVar[dict[str, bool]] = {"eager_defaults": True}


class SessionParticipant(Identity, Timestamps, Base):
    __tablename__ = "session_participants"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id"),
        UniqueConstraint("id", "student_id", "session_id"),
        ForeignKeyConstraint(
            ["enrollment_id", "student_id", "classroom_id"],
            ["enrollments.id", "enrollments.student_id", "enrollments.classroom_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("status IN ('eligible','missing','excused')", name="status"),
    )
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("quiz_sessions.id", ondelete="RESTRICT")
    )
    student_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    classroom_id: Mapped[UUID] = mapped_column(
        ForeignKey("classrooms.id", ondelete="RESTRICT")
    )
    enrollment_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(16), server_default="eligible")
