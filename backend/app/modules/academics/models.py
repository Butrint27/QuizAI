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
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Identity, Timestamps


class AcademicYear(Identity, Timestamps, Base):
    __tablename__ = "academic_years"
    __table_args__ = (
        UniqueConstraint("created_by_id", "name"),
        Index(
            "uq_academic_years_legacy_name",
            "name",
            unique=True,
            postgresql_where=text("created_by_id IS NULL"),
        ),
        CheckConstraint("ends_on > starts_on", name="date_range"),
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(50))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    semesters: Mapped[list["Semester"]] = relationship(
        back_populates="academic_year", passive_deletes="all"
    )
    classes: Mapped[list["SchoolClass"]] = relationship(
        back_populates="academic_year", passive_deletes="all"
    )


class Semester(Identity, Timestamps, Base):
    __tablename__ = "semesters"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "name"),
        UniqueConstraint("id", "academic_year_id"),
        CheckConstraint("ends_on > starts_on", name="date_range"),
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    academic_year_id: Mapped[UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(50))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    academic_year: Mapped[AcademicYear] = relationship(back_populates="semesters")


class SchoolClass(Identity, Timestamps, Base):
    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "name"),
        UniqueConstraint("id", "academic_year_id"),
        CheckConstraint("grade_level BETWEEN 9 AND 12", name="grade_level"),
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    academic_year_id: Mapped[UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(50))
    grade_level: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    academic_year: Mapped[AcademicYear] = relationship(back_populates="classes")
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="school_class", passive_deletes="all"
    )


class Subject(Identity, Timestamps, Base):
    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint("created_by_id", "name"),
        Index(
            "uq_subjects_legacy_name",
            "name",
            unique=True,
            postgresql_where=text("created_by_id IS NULL"),
        ),
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Enrollment(Identity, Timestamps, Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("id", "student_id", "class_id"),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'transferred', 'withdrawn')",
            name="status",
        ),
        CheckConstraint(
            "status <> 'approved' OR (approved_by_id IS NOT NULL AND approved_at IS NOT NULL)",
            name="approval",
        ),
        CheckConstraint("ended_at IS NULL OR ended_at >= created_at", name="end_date"),
        Index(
            "uq_enrollments_current_student",
            "student_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'approved')"),
        ),
        Index("ix_enrollments_class_status", "class_id", "status"),
    )
    student_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    class_id: Mapped[UUID] = mapped_column(
        ForeignKey("classes.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    approved_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    student = relationship("User", foreign_keys=[student_id])
    school_class: Mapped[SchoolClass] = relationship(back_populates="enrollments")


class TeachingAssignment(Identity, Timestamps, Base):
    __tablename__ = "teaching_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["class_id", "academic_year_id"],
            ["classes.id", "classes.academic_year_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["semester_id", "academic_year_id"],
            ["semesters.id", "semesters.academic_year_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("teacher_id", "class_id", "subject_id", "semester_id"),
        UniqueConstraint(
            "id",
            "teacher_id",
            "class_id",
            "subject_id",
            "academic_year_id",
            "semester_id",
        ),
        Index("ix_teaching_assignments_class_subject", "class_id", "subject_id"),
        Index("ix_teaching_assignments_semester", "semester_id"),
    )
    teacher_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    class_id: Mapped[UUID]
    subject_id: Mapped[UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT")
    )
    academic_year_id: Mapped[UUID]
    semester_id: Mapped[UUID]
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    teacher = relationship("User")
    subject: Mapped[Subject] = relationship()
