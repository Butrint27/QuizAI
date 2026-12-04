from fastapi import HTTPException
from sqlalchemy import select

from app.modules.academics.models import (
    AcademicYear,
    Classroom,
    Semester,
    Subject,
    TeachingAssignment,
)


def owned_classroom(db, user_id, classroom_id, lock=False):
    query = select(Classroom).where(
        Classroom.id == classroom_id, Classroom.owner_id == user_id
    )
    if lock:
        query = query.with_for_update()
    record = db.scalar(query)
    if record is None:
        raise HTTPException(404, "Classroom not found or not owned by you.")
    return record


def teaching(db, user_id, assignment_id, active=True):
    query = select(TeachingAssignment).where(
        TeachingAssignment.id == assignment_id, TeachingAssignment.teacher_id == user_id
    )
    if active:
        query = query.where(
            TeachingAssignment.status == "approved",
            TeachingAssignment.is_active.is_(True),
        )
    record = db.scalar(query)
    if record is None:
        raise HTTPException(404, "Authorized teaching assignment not found.")
    if active:
        for model, identifier in [
            (Classroom, record.classroom_id),
            (Subject, record.subject_id),
            (AcademicYear, record.academic_year_id),
            (Semester, record.semester_id),
        ]:
            item = db.get(model, identifier)
            if item is None or not item.is_active:
                raise HTTPException(409, "An academic prerequisite is archived.")
    return record


def can_view_classroom(db, user_id, room):
    return (
        room.owner_id == user_id
        or db.scalar(
            select(TeachingAssignment.id).where(
                TeachingAssignment.classroom_id == room.id,
                TeachingAssignment.teacher_id == user_id,
                TeachingAssignment.status == "approved",
                TeachingAssignment.is_active.is_(True),
            )
        )
        is not None
    )
