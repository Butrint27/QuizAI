from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Identity, Timestamps


class Chapter(Identity, Timestamps, Base):
    __tablename__ = "chapters"
    __table_args__ = (
        UniqueConstraint("id", "subject_id"),
        UniqueConstraint("subject_id", "position"),
        CheckConstraint("position >= 0", name="position"),
    )
    subject_id: Mapped[UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    topics: Mapped[list["LearningTopic"]] = relationship(
        back_populates="chapter", passive_deletes="all"
    )


class LearningTopic(Identity, Timestamps, Base):
    __tablename__ = "learning_topics"
    __table_args__ = (
        UniqueConstraint("id", "chapter_id"),
        UniqueConstraint("chapter_id", "position"),
        CheckConstraint("position >= 0", name="position"),
    )
    chapter_id: Mapped[UUID] = mapped_column(
        ForeignKey("chapters.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    chapter: Mapped[Chapter] = relationship(back_populates="topics")


class CurriculumProgress(Identity, Timestamps, Base):
    __tablename__ = "curriculum_progress"
    __table_args__ = (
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
        CheckConstraint(
            "(is_completed AND completed_at IS NOT NULL) OR (NOT is_completed AND completed_at IS NULL)",
            name="completion",
        ),
        Index(
            "uq_curriculum_progress_topic",
            "class_id",
            "subject_id",
            "topic_id",
            unique=True,
            postgresql_where=text("topic_id IS NOT NULL"),
        ),
        Index(
            "uq_curriculum_progress_chapter",
            "class_id",
            "subject_id",
            "chapter_id",
            unique=True,
            postgresql_where=text("topic_id IS NULL"),
        ),
        Index("ix_curriculum_progress_teacher", "teacher_id"),
    )
    class_id: Mapped[UUID] = mapped_column(
        ForeignKey("classes.id", ondelete="RESTRICT")
    )
    subject_id: Mapped[UUID]
    chapter_id: Mapped[UUID]
    topic_id: Mapped[UUID | None]
    teacher_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    is_completed: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
