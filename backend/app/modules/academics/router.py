from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_session
from app.modules.academics.models import (
    AcademicYear,
    Enrollment,
    SchoolClass,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.academics.repository import assigned_classes, assigned_subjects
from app.modules.academics.service import decide_enrollment
from app.modules.auth.dependencies import current_user, teacher
from app.modules.users.models import User

DB = Annotated[Session, Depends(get_session)]
Teacher = Annotated[User, Depends(teacher)]
Authenticated = Annotated[User, Depends(current_user)]
router = APIRouter(prefix="/api/v1/academics", tags=["Academics"])


def fields(item, *names):
    return {
        name: str(value) if isinstance(value, Decimal) else value
        for name in names
        for value in [getattr(item, name)]
    }


@router.get("/context")
def context(session: DB, user: Authenticated):
    if user.role == "teacher":
        assignments = session.scalars(
            select(TeachingAssignment).where(
                TeachingAssignment.teacher_id == user.id,
                TeachingAssignment.is_active.is_(True),
            )
        )
        return {
            "assignments": [
                fields(
                    item,
                    "id",
                    "class_id",
                    "subject_id",
                    "academic_year_id",
                    "semester_id",
                )
                for item in assignments
            ],
            "enrollments": [],
        }
    enrollments = session.scalars(
        select(Enrollment)
        .where(Enrollment.student_id == user.id)
        .order_by(Enrollment.created_at.desc())
    )
    return {
        "assignments": [],
        "enrollments": [
            fields(item, "id", "class_id", "status") for item in enrollments
        ],
    }


@router.get("/classes")
def classes(session: DB, user: Authenticated):
    ids = (
        assigned_classes(session, user.id)
        if user.role == "teacher"
        else select(Enrollment.class_id).where(Enrollment.student_id == user.id)
    )
    rows = session.scalars(
        select(SchoolClass).where(SchoolClass.id.in_(ids)).order_by(SchoolClass.name)
    )
    return [
        fields(item, "id", "name", "grade_level", "academic_year_id", "is_active")
        for item in rows
    ]


@router.get("/subjects")
def subjects(session: DB, user: Authenticated):
    ids = (
        assigned_subjects(session, user.id)
        if user.role == "teacher"
        else select(TeachingAssignment.subject_id)
        .join(Enrollment, Enrollment.class_id == TeachingAssignment.class_id)
        .where(
            Enrollment.student_id == user.id,
            Enrollment.status == "approved",
            TeachingAssignment.is_active.is_(True),
        )
    )
    return [
        fields(item, "id", "name", "description")
        for item in session.scalars(
            select(Subject).where(Subject.id.in_(ids)).order_by(Subject.name)
        )
    ]


@router.get("/periods")
def periods(session: DB, user: Teacher):
    return {
        "years": [
            fields(item, "id", "name", "starts_on", "ends_on")
            for item in session.scalars(
                select(AcademicYear).order_by(AcademicYear.starts_on.desc())
            )
        ],
        "semesters": [
            fields(item, "id", "name", "academic_year_id", "starts_on", "ends_on")
            for item in session.scalars(
                select(Semester).order_by(Semester.starts_on.desc())
            )
        ],
    }


@router.get("/enrollments")
def enrollments(session: DB, user: Teacher, offset: int = 0):
    from fastapi import HTTPException

    if offset < 0:
        raise HTTPException(422, "Offset must be nonnegative.")
    rows = session.execute(
        select(Enrollment, User)
        .join(User, User.id == Enrollment.student_id)
        .where(Enrollment.class_id.in_(assigned_classes(session, user.id)))
        .order_by(Enrollment.created_at.desc())
        .offset(offset)
        .limit(100)
    )
    return [
        {
            **fields(record, "id", "class_id", "status"),
            "student": fields(student, "id", "first_name", "last_name", "email"),
        }
        for record, student in rows
    ]


class EnrollmentDecision(BaseModel):
    approve: bool


@router.post("/enrollments/{enrollment_id}/decision")
def decision(
    enrollment_id: UUID, payload: EnrollmentDecision, session: DB, user: Teacher
):
    return fields(
        decide_enrollment(session, user.id, enrollment_id, payload.approve),
        "id",
        "status",
    )


class TransferInput(BaseModel):
    target_class_id: UUID


@router.post("/enrollments/{enrollment_id}/transfer")
def transfer(enrollment_id: UUID, payload: TransferInput, session: DB, user: Teacher):
    from app.modules.academics.service import transfer_enrollment

    return fields(
        transfer_enrollment(session, user.id, enrollment_id, payload.target_class_id),
        "id",
        "class_id",
        "status",
    )
