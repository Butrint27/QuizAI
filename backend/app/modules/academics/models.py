from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Identity, Timestamps


class AcademicYear(Identity, Timestamps, Base):
    __tablename__ = "academic_years"
    __table_args__ = (
        Index("uq_year_name", text("lower(btrim(name))"), unique=True),
        CheckConstraint("ends_on > starts_on", name="dates"),
    )
    manager_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(80))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Semester(Identity, Timestamps, Base):
    __tablename__ = "semesters"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "number"),
        UniqueConstraint("id", "academic_year_id"),
        CheckConstraint("number IN (1,2)", name="number"),
        CheckConstraint("ends_on > starts_on", name="dates"),
    )
    academic_year_id: Mapped[UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT")
    )
    number: Mapped[int] = mapped_column(Integer)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Classroom(Identity, Timestamps, Base):
    __tablename__ = "classrooms"
    __table_args__ = (
        UniqueConstraint("id", "academic_year_id"),
        Index(
            "uq_classroom_year_name",
            "academic_year_id",
            text("lower(btrim(name))"),
            unique=True,
        ),
        CheckConstraint("grade_level BETWEEN 6 AND 12", name="grade_level"),
    )
    academic_year_id: Mapped[UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT")
    )
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(50))
    grade_level: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Subject(Identity, Timestamps, Base):
    __tablename__ = "subjects"
    __table_args__ = (
        Index("uq_subject_name", text("lower(btrim(name))"), unique=True),
    )
    manager_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class TeachingAssignment(Identity, Timestamps, Base):
    __tablename__ = "teaching_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["classroom_id", "academic_year_id"],
            ["classrooms.id", "classrooms.academic_year_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["semester_id", "academic_year_id"],
            ["semesters.id", "semesters.academic_year_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("teacher_id", "classroom_id", "subject_id", "semester_id"),
        UniqueConstraint("id", "classroom_id"),
        CheckConstraint("status IN ('pending','approved','rejected')", name="status"),
    )
    teacher_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    classroom_id: Mapped[UUID]
    academic_year_id: Mapped[UUID]
    subject_id: Mapped[UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT")
    )
    semester_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Enrollment(Identity, Timestamps, Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["classroom_id", "academic_year_id"],
            ["classrooms.id", "classrooms.academic_year_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "student_id", "classroom_id"),
        Index(
            "uq_enrollment_active_year",
            "student_id",
            "academic_year_id",
            unique=True,
            postgresql_where=text("status='approved'"),
        ),
        Index(
            "uq_enrollment_pending_year",
            "student_id",
            "academic_year_id",
            unique=True,
            postgresql_where=text("status='pending'"),
        ),
        CheckConstraint(
            "status IN ('pending','approved','rejected','withdrawn','transferred')",
            name="status",
        ),
        CheckConstraint("kind IN ('enrollment','transfer')", name="kind"),
        CheckConstraint(
            "status <> 'approved' OR approved_at IS NOT NULL", name="approval"
        ),
    )
    student_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    classroom_id: Mapped[UUID]
    academic_year_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    kind: Mapped[str] = mapped_column(String(16), server_default="enrollment")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
