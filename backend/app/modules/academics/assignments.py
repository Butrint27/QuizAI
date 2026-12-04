from fastapi import HTTPException
from sqlalchemy import select

from app.modules.academics.models import (
    Classroom,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.academics.permissions import owned_classroom
from app.modules.audit.service import audit
from app.modules.auth.models import User


def request_assignment(db, user, payload):
    room = db.scalar(
        select(Classroom).where(Classroom.id == payload.classroom_id).with_for_update()
    )
    semester = db.get(Semester, payload.semester_id)
    subject = db.get(Subject, payload.subject_id)
    if (
        room is None
        or semester is None
        or subject is None
        or not room.is_active
        or not semester.is_active
        or not subject.is_active
        or semester.academic_year_id != room.academic_year_id
    ):
        raise HTTPException(
            422, "Choose a valid shared classroom, subject and semester."
        )
    existing = db.scalar(
        select(TeachingAssignment).where(
            TeachingAssignment.teacher_id == user.id,
            TeachingAssignment.classroom_id == room.id,
            TeachingAssignment.subject_id == subject.id,
            TeachingAssignment.semester_id == semester.id,
        )
    )
    if existing is not None:
        if existing.status == "rejected" or not existing.is_active:
            existing.status = "approved" if room.owner_id == user.id else "pending"
            existing.is_active = True
        return existing
    row = TeachingAssignment(
        teacher_id=user.id,
        classroom_id=room.id,
        academic_year_id=room.academic_year_id,
        subject_id=subject.id,
        semester_id=semester.id,
        status="approved" if room.owner_id == user.id else "pending",
    )
    db.add(row)
    db.flush()
    audit(db, user.id, "teaching_requested", row.id)
    return row


def decide_assignment(db, user, identifier, approve):
    row = db.get(TeachingAssignment, identifier)
    if row is None:
        raise HTTPException(404, "Teaching request not found.")
    owned_classroom(db, user.id, row.classroom_id, True)
    row = db.scalar(
        select(TeachingAssignment)
        .where(TeachingAssignment.id == identifier)
        .with_for_update()
    )
    if row.status != "pending":
        raise HTTPException(409, "Only pending teaching requests can be reviewed.")
    row.status = "approved" if approve else "rejected"
    audit(db, user.id, "teaching_" + row.status, row.id)
    db.flush()
    return row


def transfer_owner(db, user, classroom_id, teacher_id):
    room = owned_classroom(db, user.id, classroom_id, True)
    target = db.get(User, teacher_id)
    assignment = db.scalar(
        select(TeachingAssignment.id).where(
            TeachingAssignment.classroom_id == room.id,
            TeachingAssignment.teacher_id == teacher_id,
            TeachingAssignment.status == "approved",
            TeachingAssignment.is_active.is_(True),
        )
    )
    if (
        target is None
        or target.role != "teacher"
        or not target.is_active
        or assignment is None
    ):
        raise HTTPException(
            422, "Choose an active teacher already assigned to this classroom."
        )
    room.owner_id = target.id
    audit(db, user.id, "ownership_transferred", room.id, {"teacher_id": str(target.id)})
    db.flush()
    return room


def archive_assignment(db, user, identifier):
    from datetime import UTC, datetime

    from app.modules.assessments.models import Quiz, QuizSession

    row = db.scalar(
        select(TeachingAssignment)
        .where(TeachingAssignment.id == identifier)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Assignment not found.")
    room = db.get(Classroom, row.classroom_id)
    if row.teacher_id != user.id and room.owner_id != user.id:
        raise HTTPException(
            403, "Only the teacher or classroom owner may archive this assignment."
        )
    if db.scalar(
        select(QuizSession.id)
        .join(Quiz, Quiz.id == QuizSession.quiz_id)
        .where(
            Quiz.assignment_id == row.id,
            QuizSession.status == "scheduled",
            QuizSession.closes_at > datetime.now(UTC),
        )
        .limit(1)
    ):
        raise HTTPException(
            409,
            "Close or cancel active/scheduled assessments before archiving this assignment.",
        )
    row.is_active = False
    audit(db, user.id, "assignment_archived", row.id)
    return row
