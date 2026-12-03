from datetime import datetime
from decimal import Decimal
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Identity, Timestamps


class Quiz(Identity, Timestamps, Base):
    __tablename__ = "quizzes"
    __table_args__ = (
        ForeignKeyConstraint(
            [
                "assignment_id",
                "teacher_id",
                "class_id",
                "subject_id",
                "academic_year_id",
                "semester_id",
            ],
            [
                "teaching_assignments.id",
                "teaching_assignments.teacher_id",
                "teaching_assignments.class_id",
                "teaching_assignments.subject_id",
                "teaching_assignments.academic_year_id",
                "teaching_assignments.semester_id",
            ],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "class_id"),
        UniqueConstraint("id", "subject_id"),
        CheckConstraint(
            "status IN ('draft','generating','under_review','scheduled','active','finalizing','closed','cancelled')",
            name="status",
        ),
        CheckConstraint(
            "difficulty IN ('easy','medium','hard','mixed')", name="difficulty"
        ),
        CheckConstraint("language IN ('en','sq')", name="language"),
        CheckConstraint("question_count BETWEEN 1 AND 30", name="question_count"),
        CheckConstraint("max_points > 0 AND max_points <= 10000", name="max_points"),
        CheckConstraint(
            "(opens_at IS NULL AND closes_at IS NULL) OR (opens_at IS NOT NULL AND closes_at IS NOT NULL AND closes_at > opens_at)",
            name="schedule",
        ),
        CheckConstraint(
            "status NOT IN ('scheduled','active','finalizing','closed') OR (published_at IS NOT NULL AND opens_at IS NOT NULL AND closes_at IS NOT NULL)",
            name="published_schedule",
        ),
        CheckConstraint(
            "status <> 'cancelled' OR cancelled_at IS NOT NULL", name="cancellation"
        ),
        CheckConstraint("draft_revision >= 0", name="draft_revision"),
        Index("ix_quizzes_teacher_status", "teacher_id", "status"),
        Index("ix_quizzes_class_subject", "class_id", "subject_id"),
        Index("ix_quizzes_status_closes", "status", "closes_at"),
        Index("ix_quizzes_opens", "opens_at"),
        Index("ix_quizzes_assignment", "assignment_id"),
        Index("ix_quizzes_period", "academic_year_id", "semester_id"),
    )
    assignment_id: Mapped[UUID]
    teacher_id: Mapped[UUID]
    class_id: Mapped[UUID]
    subject_id: Mapped[UUID]
    academic_year_id: Mapped[UUID]
    semester_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(16), server_default="mixed")
    language: Mapped[str] = mapped_column(String(2), server_default="en")
    question_count: Mapped[int] = mapped_column(Integer)
    max_points: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), server_default="draft")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(String(500))
    draft_revision: Mapped[int] = mapped_column(Integer, server_default="0")
    assignment = relationship("TeachingAssignment")
    questions: Mapped[list["Question"]] = relationship(
        back_populates="quiz", passive_deletes="all", order_by="Question.position"
    )
    topics: Mapped[list["QuizTopic"]] = relationship(
        back_populates="quiz", passive_deletes="all"
    )


class QuizTopic(Identity, Timestamps, Base):
    __tablename__ = "quiz_topics"
    __table_args__ = (
        ForeignKeyConstraint(
            ["quiz_id", "subject_id"],
            ["quizzes.id", "quizzes.subject_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["chapter_id", "subject_id"],
            ["chapters.id", "chapters.subject_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["topic_id", "chapter_id"],
            ["learning_topics.id", "learning_topics.chapter_id"],
            ondelete="RESTRICT",
        ),
        Index(
            "uq_quiz_topics_topic",
            "quiz_id",
            "topic_id",
            unique=True,
            postgresql_where=sql_text("topic_id IS NOT NULL"),
        ),
        Index(
            "uq_quiz_topics_chapter",
            "quiz_id",
            "chapter_id",
            unique=True,
            postgresql_where=sql_text("topic_id IS NULL"),
        ),
    )
    quiz_id: Mapped[UUID]
    subject_id: Mapped[UUID]
    chapter_id: Mapped[UUID]
    topic_id: Mapped[UUID | None]
    chapter_title: Mapped[str] = mapped_column(String(255))
    topic_title: Mapped[str | None] = mapped_column(String(255))
    quiz: Mapped[Quiz] = relationship(back_populates="topics")


class Question(Identity, Timestamps, Base):
    __tablename__ = "questions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["quiz_id", "subject_id"],
            ["quizzes.id", "quizzes.subject_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["chapter_id", "subject_id"],
            ["chapters.id", "chapters.subject_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["topic_id", "chapter_id"],
            ["learning_topics.id", "learning_topics.chapter_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "quiz_id"),
        UniqueConstraint("quiz_id", "position"),
        CheckConstraint("position >= 0", name="position"),
        CheckConstraint(
            "length(btrim(text)) > 0 AND length(btrim(explanation)) > 0", name="content"
        ),
        CheckConstraint("difficulty IN ('easy','medium','hard')", name="difficulty"),
    )
    quiz_id: Mapped[UUID]
    subject_id: Mapped[UUID]
    chapter_id: Mapped[UUID]
    topic_id: Mapped[UUID | None]
    chapter_title: Mapped[str] = mapped_column(String(255))
    topic_title: Mapped[str | None] = mapped_column(String(255))
    text: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(16))
    position: Mapped[int] = mapped_column(Integer)
    is_approved: Mapped[bool] = mapped_column(Boolean, server_default=sql_text("false"))
    generation_metadata: Mapped[dict] = mapped_column(
        JSONB, server_default=sql_text("'{}'::jsonb")
    )
    quiz: Mapped[Quiz] = relationship(back_populates="questions")
    options: Mapped[list["QuestionOption"]] = relationship(
        back_populates="question",
        passive_deletes="all",
        order_by="QuestionOption.position",
    )


class QuestionOption(Identity, Timestamps, Base):
    __tablename__ = "question_options"
    __table_args__ = (
        UniqueConstraint("id", "question_id"),
        UniqueConstraint("question_id", "position"),
        CheckConstraint("position BETWEEN 0 AND 3", name="position"),
        CheckConstraint("length(btrim(text)) > 0", name="content"),
        Index(
            "uq_question_options_normalized_text",
            "question_id",
            sql_text("lower(btrim(text))"),
            unique=True,
        ),
        Index(
            "uq_question_options_correct",
            "question_id",
            unique=True,
            postgresql_where=sql_text("is_correct"),
        ),
    )
    question_id: Mapped[UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT")
    )
    text: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    is_correct: Mapped[bool] = mapped_column(Boolean, server_default=sql_text("false"))
    question: Mapped[Question] = relationship(back_populates="options")
