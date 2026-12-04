from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import or_, select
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
        rows = session.execute(
            select(TeachingAssignment, AcademicYear.name, Semester.name)
            .join(AcademicYear, TeachingAssignment.academic_year_id == AcademicYear.id)
            .join(Semester, TeachingAssignment.semester_id == Semester.id)
            .where(
                TeachingAssignment.teacher_id == user.id,
                TeachingAssignment.is_active.is_(True),
            )
            .order_by(
                AcademicYear.starts_on.desc(),
                Semester.starts_on.desc(),
                TeachingAssignment.id,
            )
        ).all()
        return {
            "assignments": [
                {
                    **fields(
                        item,
                        "id",
                        "class_id",
                        "subject_id",
                        "academic_year_id",
                        "semester_id",
                    ),
                    "academic_year_name": year_name,
                    "semester_name": semester_name,
                }
                for item, year_name, semester_name in rows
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
        select(SchoolClass)
        .where(
            or_(SchoolClass.id.in_(ids), SchoolClass.created_by_id == user.id)
            if user.role == "teacher"
            else SchoolClass.id.in_(ids)
        )
        .order_by(SchoolClass.name)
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
            select(Subject)
            .where(
                or_(Subject.id.in_(ids), Subject.created_by_id == user.id)
                if user.role == "teacher"
                else Subject.id.in_(ids)
            )
            .order_by(Subject.name)
        )
    ]


@router.get("/periods")
def periods(session: DB, user: Teacher):
    return {
        "years": [
            fields(item, "id", "name", "starts_on", "ends_on")
            for item in session.scalars(
                select(AcademicYear)
                .where(management.visible("years", user.id))
                .order_by(AcademicYear.starts_on.desc())
            )
        ],
        "semesters": [
            fields(item, "id", "name", "academic_year_id", "starts_on", "ends_on")
            for item in session.scalars(
                select(Semester)
                .where(management.visible("semesters", user.id))
                .order_by(Semester.starts_on.desc())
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


from typing import Literal

from app.modules.academics import management
from app.modules.academics.schemas import (
    AssignmentInput,
    ClassInput,
    SemesterInput,
    SubjectInput,
    YearInput,
)


@router.get("/management")
def academic_management(session: DB, user: Teacher):
    return management.workspace(session, user.id)


@router.post("/years", status_code=201)
def create_years(payload: YearInput, session: DB, user: Teacher):
    return management.output(
        "years", management.save_resource(session, user.id, "years", payload), user.id
    )


@router.put("/years/{resource_id}")
def edit_years(resource_id: UUID, payload: YearInput, session: DB, user: Teacher):
    return management.output(
        "years",
        management.save_resource(session, user.id, "years", payload, resource_id),
        user.id,
    )


@router.post("/semesters", status_code=201)
def create_semesters(payload: SemesterInput, session: DB, user: Teacher):
    return management.output(
        "semesters",
        management.save_resource(session, user.id, "semesters", payload),
        user.id,
    )


@router.put("/semesters/{resource_id}")
def edit_semesters(
    resource_id: UUID, payload: SemesterInput, session: DB, user: Teacher
):
    return management.output(
        "semesters",
        management.save_resource(session, user.id, "semesters", payload, resource_id),
        user.id,
    )


@router.post("/classes", status_code=201)
def create_classes(payload: ClassInput, session: DB, user: Teacher):
    return management.output(
        "classes",
        management.save_resource(session, user.id, "classes", payload),
        user.id,
    )


@router.put("/classes/{resource_id}")
def edit_classes(resource_id: UUID, payload: ClassInput, session: DB, user: Teacher):
    return management.output(
        "classes",
        management.save_resource(session, user.id, "classes", payload, resource_id),
        user.id,
    )


@router.post("/subjects", status_code=201)
def create_subjects(payload: SubjectInput, session: DB, user: Teacher):
    return management.output(
        "subjects",
        management.save_resource(session, user.id, "subjects", payload),
        user.id,
    )


@router.put("/subjects/{resource_id}")
def edit_subjects(resource_id: UUID, payload: SubjectInput, session: DB, user: Teacher):
    return management.output(
        "subjects",
        management.save_resource(session, user.id, "subjects", payload, resource_id),
        user.id,
    )


@router.post("/assignments", status_code=201)
def create_assignments(payload: AssignmentInput, session: DB, user: Teacher):
    return management.output(
        "assignments",
        management.save_resource(session, user.id, "assignments", payload),
        user.id,
    )


@router.put("/assignments/{resource_id}")
def edit_assignments(
    resource_id: UUID, payload: AssignmentInput, session: DB, user: Teacher
):
    return management.output(
        "assignments",
        management.save_resource(session, user.id, "assignments", payload, resource_id),
        user.id,
    )


@router.post("/{kind}/{resource_id}/archive")
def archive_academic_resource(
    kind: Literal["years", "semesters", "classes", "subjects", "assignments"],
    resource_id: UUID,
    session: DB,
    user: Teacher,
):
    return management.output(
        kind, management.archive_resource(session, user.id, kind, resource_id), user.id
    )


@router.get("/students")
def student_directory(
    session: DB,
    user: Teacher,
    class_id: UUID | None = None,
    q: str = Query(default="", max_length=100),
    offset: int = Query(default=0, ge=0),
):
    query = (
        select(Enrollment, User)
        .join(User, User.id == Enrollment.student_id)
        .where(Enrollment.class_id.in_(assigned_classes(session, user.id)))
    )
    if class_id:
        query = query.where(Enrollment.class_id == class_id)
    if q.strip():
        query = query.where(
            (User.first_name + " " + User.last_name).ilike("%" + q.strip() + "%")
        )
    rows = session.execute(
        query.order_by(User.last_name, User.first_name, Enrollment.id)
        .offset(offset)
        .limit(101)
    ).all()
    return {
        "items": [
            {
                **fields(record, "id", "class_id", "status"),
                "student": fields(student, "id", "first_name", "last_name", "email"),
            }
            for record, student in rows[:100]
        ],
        "has_more": len(rows) > 100,
    }
