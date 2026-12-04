from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select

from app.api.dependencies import DB, Student, Teacher
from app.modules.academics.assignments import (
    decide_assignment,
    request_assignment,
    transfer_owner,
)
from app.modules.academics.enrollments import (
    cancel_request,
    decide_membership,
    request_membership,
)
from app.modules.academics.models import (
    AcademicYear,
    Classroom,
    Enrollment,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.academics.permissions import can_view_classroom
from app.modules.academics.resources import archive_resource, create_year, edit_resource
from app.modules.academics.schemas import (
    AssignmentInput,
    ClassroomInput,
    Decision,
    EnrollmentInput,
    OwnershipInput,
    SemesterInput,
    SubjectInput,
    YearInput,
)
from app.modules.auth.models import User

router = APIRouter(prefix="/api/v1", tags=["Academic organization"])


from app.modules.academics.queries import assignment_output, record


@router.get("/academics/catalog")
def catalog(db: DB, user: Teacher):
    years = db.scalars(
        select(AcademicYear).order_by(AcademicYear.starts_on.desc())
    ).all()
    rooms = db.scalars(select(Classroom).order_by(Classroom.name)).all()
    assignments = db.scalars(
        select(TeachingAssignment).where(
            or_(
                TeachingAssignment.teacher_id == user.id,
                TeachingAssignment.classroom_id.in_(
                    select(Classroom.id).where(Classroom.owner_id == user.id)
                ),
            )
        )
    ).all()
    return {
        "years": [dict(record(y), can_manage=y.manager_id == user.id) for y in years],
        "semesters": [
            record(s) for s in db.scalars(select(Semester).order_by(Semester.number))
        ],
        "classrooms": [
            {
                **record(r),
                "academic_year": db.get(AcademicYear, r.academic_year_id).name,
                "owner_name": db.get(User, r.owner_id).first_name
                + " "
                + db.get(User, r.owner_id).last_name,
                "is_owner": r.owner_id == user.id,
                "can_view": bool(can_view_classroom(db, user.id, r)),
                "student_count": db.scalar(
                    select(func.count())
                    .select_from(Enrollment)
                    .where(
                        Enrollment.classroom_id == r.id, Enrollment.status == "approved"
                    )
                ),
            }
            for r in rooms
        ],
        "subjects": [
            dict(record(s), can_manage=s.manager_id == user.id)
            for s in db.scalars(select(Subject).order_by(Subject.name))
        ],
        "assignments": [assignment_output(db, a) for a in assignments],
    }


@router.post("/academics/years", status_code=201)
def year_create(payload: YearInput, db: DB, user: Teacher):
    return record(create_year(db, user, payload))


@router.put("/academics/years/{identifier}")
def year_edit(identifier: UUID, payload: YearInput, db: DB, user: Teacher):
    return record(edit_resource(db, user, "years", identifier, payload))


@router.put("/academics/semesters/{identifier}")
def semester_edit(identifier: UUID, payload: SemesterInput, db: DB, user: Teacher):
    return record(edit_resource(db, user, "semesters", identifier, payload))


@router.post("/academics/classrooms", status_code=201)
def classroom_create(payload: ClassroomInput, db: DB, user: Teacher):
    year = db.get(AcademicYear, payload.academic_year_id)
    if year is None or not year.is_active:
        raise HTTPException(422, "Choose an active academic year.")
    room = Classroom(owner_id=user.id, **payload.model_dump())
    db.add(room)
    db.flush()
    return record(room)


@router.put("/academics/classrooms/{identifier}")
def classroom_edit(identifier: UUID, payload: ClassroomInput, db: DB, user: Teacher):
    return record(edit_resource(db, user, "classrooms", identifier, payload))


@router.post("/academics/subjects", status_code=201)
def subject_create(payload: SubjectInput, db: DB, user: Teacher):
    row = Subject(manager_id=user.id, **payload.model_dump())
    db.add(row)
    db.flush()
    return record(row)


@router.put("/academics/subjects/{identifier}")
def subject_edit(identifier: UUID, payload: SubjectInput, db: DB, user: Teacher):
    return record(edit_resource(db, user, "subjects", identifier, payload))


@router.post("/academics/{kind}/{identifier}/archive")
def archive(kind: str, identifier: UUID, db: DB, user: Teacher):
    if kind == "assignments":
        from app.modules.academics.assignments import archive_assignment

        return assignment_output(db, archive_assignment(db, user, identifier))
    if kind not in ("years", "semesters", "classrooms", "subjects"):
        raise HTTPException(404, "Resource type not found.")
    return record(archive_resource(db, user, kind, identifier))


@router.post("/academics/assignments", status_code=201)
def assignment_request(payload: AssignmentInput, db: DB, user: Teacher):
    return assignment_output(db, request_assignment(db, user, payload))


@router.post("/academics/assignments/{identifier}/decision")
def assignment_decide(identifier: UUID, payload: Decision, db: DB, user: Teacher):
    return assignment_output(
        db, decide_assignment(db, user, identifier, payload.approve)
    )


@router.post("/academics/classrooms/{identifier}/ownership")
def owner_transfer(identifier: UUID, payload: OwnershipInput, db: DB, user: Teacher):
    return record(transfer_owner(db, user, identifier, payload.teacher_id))


@router.get("/academics/students")
def students(
    db: DB,
    user: Teacher,
    classroom_id: UUID | None = None,
    q: str = "",
    offset: int = Query(0, ge=0),
):
    owned = select(Classroom.id).where(Classroom.owner_id == user.id)
    assigned = select(TeachingAssignment.classroom_id).where(
        TeachingAssignment.teacher_id == user.id,
        TeachingAssignment.status == "approved",
        TeachingAssignment.is_active.is_(True),
    )
    query = (
        select(Enrollment, User, Classroom)
        .join(User, User.id == Enrollment.student_id)
        .join(Classroom, Classroom.id == Enrollment.classroom_id)
        .where(
            or_(
                Classroom.id.in_(owned),
                (Classroom.id.in_(assigned) & (Enrollment.status == "approved")),
            )
        )
    )
    if classroom_id:
        query = query.where(Classroom.id == classroom_id)
    if q:
        query = query.where(
            func.concat(User.first_name, " ", User.last_name, " ", User.email).ilike(
                "%" + q[:100] + "%"
            )
        )
    return [
        {
            **record(e),
            "student": {
                "id": s.id,
                "first_name": s.first_name,
                "last_name": s.last_name,
                "email": s.email,
            },
            "classroom_name": c.name,
            "academic_year": db.get(AcademicYear, c.academic_year_id).name,
            "can_manage": c.owner_id == user.id,
            "can_review": c.owner_id == user.id and e.status == "pending",
        }
        for e, s, c in db.execute(
            query.order_by(Enrollment.created_at.desc()).offset(offset).limit(50)
        )
    ]


@router.post("/academics/enrollments/{identifier}/decision")
def enrollment_decide(identifier: UUID, payload: Decision, db: DB, user: Teacher):
    return record(decide_membership(db, user, identifier, payload.approve))


@router.get("/student/memberships")
def memberships(db: DB, user: Student):
    return [
        {
            **record(e),
            "classroom_name": c.name,
            "grade_level": c.grade_level,
            "academic_year": y.name,
        }
        for e, c, y in db.execute(
            select(Enrollment, Classroom, AcademicYear)
            .join(Classroom, Classroom.id == Enrollment.classroom_id)
            .join(AcademicYear, AcademicYear.id == Enrollment.academic_year_id)
            .where(Enrollment.student_id == user.id)
            .order_by(AcademicYear.starts_on.desc(), Enrollment.created_at.desc())
        )
    ]


@router.post("/student/enrollments", status_code=201)
def enrollment_request(payload: EnrollmentInput, db: DB, user: Student):
    return record(request_membership(db, user, payload.classroom_id))


@router.post("/student/enrollments/{identifier}/cancel")
def enrollment_cancel(identifier: UUID, db: DB, user: Student):
    return record(cancel_request(db, user, identifier))


@router.get("/academics/classrooms/{identifier}")
def classroom_detail(identifier: UUID, db: DB, user: Teacher):
    room = db.get(Classroom, identifier)
    if room is None or not can_view_classroom(db, user.id, room):
        raise HTTPException(404, "Authorized classroom not found.")
    rows = db.scalars(
        select(TeachingAssignment).where(TeachingAssignment.classroom_id == room.id)
    ).all()
    return {
        "classroom": {
            **record(room),
            "is_owner": room.owner_id == user.id,
            "academic_year": db.get(AcademicYear, room.academic_year_id).name,
        },
        "assignments": [assignment_output(db, a) for a in rows],
        "students": students(db, user, identifier, "", 0),
    }


@router.get("/teacher/dashboard")
def teacher_dashboard(db: DB, user: Teacher):
    from datetime import UTC, datetime

    from app.modules.assessments.models import Quiz, QuizSession
    from app.modules.attempts.models import Attempt

    own = select(TeachingAssignment.id).where(TeachingAssignment.teacher_id == user.id)
    rooms = select(TeachingAssignment.classroom_id).where(
        TeachingAssignment.teacher_id == user.id,
        TeachingAssignment.status == "approved",
        TeachingAssignment.is_active.is_(True),
    )
    owner_rooms = select(Classroom.id).where(Classroom.owner_id == user.id)
    now = datetime.now(UTC)
    active = db.execute(
        select(QuizSession, Quiz.title, Classroom.name, Subject.name)
        .join(Quiz, Quiz.id == QuizSession.quiz_id)
        .join(TeachingAssignment, TeachingAssignment.id == Quiz.assignment_id)
        .join(Classroom, Classroom.id == TeachingAssignment.classroom_id)
        .join(Subject, Subject.id == TeachingAssignment.subject_id)
        .where(
            Quiz.assignment_id.in_(own),
            QuizSession.status == "scheduled",
            QuizSession.opens_at <= now,
            QuizSession.closes_at > now,
        )
    ).all()
    recent = db.execute(
        select(Attempt, Quiz.title, User.first_name, User.last_name)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
        .join(User, User.id == Attempt.student_id)
        .where(Quiz.assignment_id.in_(own), Attempt.status != "in_progress")
        .order_by(Attempt.submitted_at.desc())
        .limit(5)
    ).all()
    from app.modules.assessments.models import SessionParticipant
    from app.modules.grading.effective import effective_grade

    def recent_grade(attempt):
        return effective_grade(
            db,
            db.get(SessionParticipant, attempt.participant_id),
            db.get(QuizSession, attempt.session_id),
            attempt,
        )

    return {
        "classroom_count": db.scalar(
            select(func.count(func.distinct(TeachingAssignment.classroom_id))).where(
                TeachingAssignment.id.in_(own),
                TeachingAssignment.status == "approved",
                TeachingAssignment.is_active.is_(True),
            )
        ),
        "student_count": db.scalar(
            select(func.count(func.distinct(Enrollment.student_id))).where(
                Enrollment.classroom_id.in_(rooms), Enrollment.status == "approved"
            )
        ),
        "pending_enrollments": db.scalar(
            select(func.count())
            .select_from(Enrollment)
            .where(
                Enrollment.classroom_id.in_(owner_rooms), Enrollment.status == "pending"
            )
        ),
        "active_count": len(active),
        "server_now": now,
        "active_sessions": [
            {
                "id": s.id,
                "quiz_id": s.quiz_id,
                "title": title,
                "classroom": room,
                "subject": subject,
                "closes_at": s.closes_at,
            }
            for s, title, room, subject in active
        ],
        "recent_submissions": [
            {
                "attempt_id": a.id,
                "student": first + " " + last,
                "title": title,
                "letter_grade": (recent_grade(a)["grade"] or {}).get(
                    "letter_grade", "Excused"
                ),
                "percentage": (recent_grade(a)["grade"] or {}).get("percentage"),
                "earned_points": (recent_grade(a)["grade"] or {}).get(
                    "earned_points", ""
                ),
                "max_points": str(a.max_points),
            }
            for a, title, first, last in recent
        ],
    }


@router.get("/student/workspace")
def student_workspace(db: DB, user: Student):
    current = db.execute(
        select(Enrollment, Classroom, AcademicYear)
        .join(Classroom, Classroom.id == Enrollment.classroom_id)
        .join(AcademicYear, AcademicYear.id == Enrollment.academic_year_id)
        .where(
            Enrollment.student_id == user.id,
            Enrollment.status.in_(["approved", "pending"]),
        )
        .order_by(AcademicYear.starts_on.desc(), Enrollment.created_at)
    ).all()
    approved = [e.classroom_id for e, _, _ in current if e.status == "approved"]
    subjects = db.execute(
        select(
            TeachingAssignment,
            Subject.name,
            User.first_name,
            User.last_name,
            Classroom.name,
            AcademicYear.name,
        )
        .join(Subject, Subject.id == TeachingAssignment.subject_id)
        .join(User, User.id == TeachingAssignment.teacher_id)
        .join(Classroom, Classroom.id == TeachingAssignment.classroom_id)
        .join(AcademicYear, AcademicYear.id == TeachingAssignment.academic_year_id)
        .join(Semester, Semester.id == TeachingAssignment.semester_id)
        .where(
            TeachingAssignment.classroom_id.in_(approved),
            TeachingAssignment.status == "approved",
            TeachingAssignment.is_active.is_(True),
            Subject.is_active.is_(True),
            Classroom.is_active.is_(True),
            AcademicYear.is_active.is_(True),
            Semester.is_active.is_(True),
        )
    ).all()
    from app.modules.attempts.listing import available_count, student_sessions

    return {
        "sessions": student_sessions(db, user),
        "available_count": available_count(db, user),
        "memberships": [
            {
                **record(e),
                "classroom_name": c.name,
                "grade_level": c.grade_level,
                "academic_year": y.name,
            }
            for e, c, y in current
        ],
        "subjects": [
            {
                "assignment_id": a.id,
                "subject_id": a.subject_id,
                "name": name,
                "teacher": first + " " + last,
                "classroom_id": a.classroom_id,
                "classroom": room,
                "academic_year": year,
                "semester_id": a.semester_id,
            }
            for a, name, first, last, room, year in subjects
        ],
        "classroom_count": len(set(approved)),
        "subject_count": len({a.subject_id for a, *_ in subjects}),
    }


@router.post("/academics/enrollments/{identifier}/withdraw")
def withdraw_enrollment(identifier: UUID, db: DB, user: Teacher):
    from datetime import UTC, datetime

    from app.modules.academics.permissions import owned_classroom

    row = db.get(Enrollment, identifier)
    if row is None:
        raise HTTPException(404, "Enrollment not found.")
    owned_classroom(db, user.id, row.classroom_id, True)
    db.scalar(select(User).where(User.id == row.student_id).with_for_update())
    row = db.scalar(
        select(Enrollment).where(Enrollment.id == identifier).with_for_update()
    )
    if row.status != "approved":
        raise HTTPException(
            409,
            "Only an approved membership can be withdrawn. Review pending requests separately.",
        )
    row.status = "withdrawn"
    row.ended_at = datetime.now(UTC)
    from app.modules.audit.service import audit

    audit(db, user.id, "enrollment_withdrawn", row.id)
    db.flush()
    return record(row)
