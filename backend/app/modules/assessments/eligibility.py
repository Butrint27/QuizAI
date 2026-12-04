from datetime import UTC, datetime

from sqlalchemy import select

from app.modules.academics.models import (
    AcademicYear,
    Classroom,
    Enrollment,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.auth.models import User


def active_assignments():
    return (
        select(TeachingAssignment.id)
        .join(Classroom, Classroom.id == TeachingAssignment.classroom_id)
        .join(AcademicYear, AcademicYear.id == TeachingAssignment.academic_year_id)
        .join(Semester, Semester.id == TeachingAssignment.semester_id)
        .join(Subject, Subject.id == TeachingAssignment.subject_id)
        .where(
            TeachingAssignment.status == "approved",
            TeachingAssignment.is_active.is_(True),
            Classroom.is_active.is_(True),
            AcademicYear.is_active.is_(True),
            Semester.is_active.is_(True),
            Subject.is_active.is_(True),
        )
    )


def roster(assignment, student_id=None):
    query = (
        select(Enrollment)
        .join(User, User.id == Enrollment.student_id)
        .where(
            Enrollment.classroom_id == assignment.classroom_id,
            Enrollment.academic_year_id == assignment.academic_year_id,
            Enrollment.status == "approved",
            User.is_active.is_(True),
            User.role == "student",
            select(TeachingAssignment.id)
            .where(
                TeachingAssignment.id == assignment.id,
                TeachingAssignment.id.in_(active_assignments()),
            )
            .exists(),
        )
    )
    return query.where(Enrollment.student_id == student_id) if student_id else query


def state(session, now=None):
    now = now or datetime.now(UTC)
    if session.status != "scheduled":
        return session.status
    if now >= session.closes_at:
        return "finalizing"
    return "upcoming" if now < session.opens_at else "active"


def open_for_entry(session, now=None):
    return state(session, now) == "active"
