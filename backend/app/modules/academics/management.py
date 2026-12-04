"""Teacher-scoped academic administration; no implicit grants over legacy data."""

from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError

from app.modules.academics.models import (
    AcademicYear,
    Enrollment,
    SchoolClass,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.audit.models import AuditLog
from app.modules.curriculum.models import Chapter, CurriculumProgress, LearningTopic
from app.modules.quizzes.models import Quiz

MODELS = {
    "years": AcademicYear,
    "semesters": Semester,
    "classes": SchoolClass,
    "subjects": Subject,
    "assignments": TeachingAssignment,
}
ASSIGNMENT_KEYS = {
    "years": "academic_year_id",
    "semesters": "semester_id",
    "classes": "class_id",
    "subjects": "subject_id",
}


def visible(kind, teacher_id):
    model = MODELS[kind]
    if kind == "assignments":
        return model.teacher_id == teacher_id
    assigned = select(getattr(TeachingAssignment, ASSIGNMENT_KEYS[kind])).where(
        TeachingAssignment.teacher_id == teacher_id
    )
    return or_(model.created_by_id == teacher_id, model.id.in_(assigned))


def allowed(session, kind, teacher_id, resource_id, *, editable=False, active=False):
    model = MODELS[kind]
    query = select(model).where(model.id == resource_id, visible(kind, teacher_id))
    if editable:
        query = query.where(
            (model.teacher_id if kind == "assignments" else model.created_by_id)
            == teacher_id
        ).with_for_update()
    elif active:
        query = query.with_for_update(read=True)
    record = session.scalar(query)
    if record is None:
        raise HTTPException(
            404, "Academic resource not found or not editable in your workspace."
        )
    if active and not record.is_active:
        raise HTTPException(409, "Restore the archived prerequisite before using it.")
    return record


def ensure_can_archive(session, kind, record):
    if kind == "assignments":
        blocked = session.scalar(
            select(Quiz.id)
            .where(
                Quiz.assignment_id == record.id,
                Quiz.status.not_in(["closed", "cancelled"]),
            )
            .limit(1)
        )
    else:
        blocked = session.scalar(
            select(TeachingAssignment.id)
            .where(
                getattr(TeachingAssignment, ASSIGNMENT_KEYS[kind]) == record.id,
                TeachingAssignment.is_active.is_(True),
            )
            .limit(1)
        )
        if kind == "classes" and not blocked:
            blocked = session.scalar(
                select(Enrollment.id)
                .where(
                    Enrollment.class_id == record.id,
                    Enrollment.status.in_(["pending", "approved"]),
                )
                .limit(1)
            )
        if kind == "years" and not blocked:
            blocked = session.scalar(
                select(Semester.id)
                .where(
                    Semester.academic_year_id == record.id, Semester.is_active.is_(True)
                )
                .limit(1)
            ) or session.scalar(
                select(SchoolClass.id)
                .where(
                    SchoolClass.academic_year_id == record.id,
                    SchoolClass.is_active.is_(True),
                )
                .limit(1)
            )
    if blocked:
        raise HTTPException(
            409,
            "This resource still has active assignments, assessments, enrollments or child records. Complete or archive those first; history is preserved.",
        )


def save_resource(session, teacher_id, kind, payload, resource_id=None):
    values = payload.model_dump()
    record = (
        allowed(session, kind, teacher_id, resource_id, editable=True)
        if resource_id
        else None
    )
    if (
        record
        and kind in ("semesters", "classes")
        and record.academic_year_id != values["academic_year_id"]
    ):
        raise HTTPException(
            409, "An existing class or semester cannot move to another academic year."
        )
    if kind in ("semesters", "classes", "assignments"):
        year = allowed(
            session, "years", teacher_id, values["academic_year_id"], active=True
        )
        if year.created_by_id is not None and year.created_by_id != teacher_id:
            raise HTTPException(403, "The academic year belongs to another teacher.")
        if (
            kind == "semesters"
            and not year.starts_on
            <= values["starts_on"]
            < values["ends_on"]
            <= year.ends_on
        ):
            raise HTTPException(422, "Semester dates must be within the academic year.")
    if kind == "years" and record:
        children = session.scalars(
            select(Semester).where(Semester.academic_year_id == record.id)
        ).all()
        if any(
            not values["starts_on"] <= c.starts_on < c.ends_on <= values["ends_on"]
            for c in children
        ):
            raise HTTPException(
                422, "Academic year dates must contain all existing semesters."
            )
    if kind == "assignments":
        for parent, key in (
            ("semesters", "semester_id"),
            ("classes", "class_id"),
            ("subjects", "subject_id"),
        ):
            child = allowed(session, parent, teacher_id, values[key], active=True)
            if child.created_by_id is not None and child.created_by_id != teacher_id:
                raise HTTPException(
                    403,
                    "You cannot assign yourself to another teacher's private resources.",
                )
            if child.created_by_id is None and not session.scalar(
                select(TeachingAssignment.id)
                .where(
                    TeachingAssignment.teacher_id == teacher_id,
                    getattr(TeachingAssignment, ASSIGNMENT_KEYS[parent]) == child.id,
                    TeachingAssignment.is_active.is_(True),
                )
                .limit(1)
            ):
                raise HTTPException(
                    403,
                    "Shared legacy resources require an existing active teaching association.",
                )
            if (
                parent != "subjects"
                and child.academic_year_id != values["academic_year_id"]
            ):
                raise HTTPException(
                    422,
                    "The class and semester must belong to the selected academic year.",
                )
        if (
            record
            and any(
                getattr(record, key) != values[key]
                for key in ("academic_year_id", "semester_id", "class_id", "subject_id")
            )
            and session.scalar(
                select(Quiz.id).where(Quiz.assignment_id == record.id).limit(1)
            )
        ):
            raise HTTPException(
                409, "An assignment used by assessments cannot change its associations."
            )
    if record and not values["is_active"]:
        ensure_can_archive(session, kind, record)
    if record is None:
        record = MODELS[kind](
            id=uuid4(),
            **values,
            **(
                {"teacher_id": teacher_id}
                if kind == "assignments"
                else {"created_by_id": teacher_id}
            ),
        )
        session.add(record)
    else:
        for key, value in values.items():
            setattr(record, key, value)
    try:
        session.flush()
    except IntegrityError:
        raise HTTPException(
            409,
            "A duplicate name or teaching assignment already exists in this workspace.",
        ) from None
    session.add(
        AuditLog(
            actor_id=teacher_id,
            action="academic_resource_saved",
            resource_type=kind,
            resource_id=record.id,
            details={"created": resource_id is None},
        )
    )
    return record


def archive_resource(session, teacher_id, kind, resource_id):
    record = allowed(session, kind, teacher_id, resource_id, editable=True)
    ensure_can_archive(session, kind, record)
    record.is_active = False
    session.add(
        AuditLog(
            actor_id=teacher_id,
            action="academic_resource_archived",
            resource_type=kind,
            resource_id=record.id,
            details={},
        )
    )
    session.flush()
    return record


def output(kind, record, teacher_id):
    fields = {
        "id": record.id,
        "is_active": record.is_active,
        "can_edit": (
            record.teacher_id if kind == "assignments" else record.created_by_id
        )
        == teacher_id,
    }
    keys = {
        "years": ("name", "starts_on", "ends_on"),
        "semesters": ("name", "academic_year_id", "starts_on", "ends_on"),
        "classes": ("name", "academic_year_id", "grade_level"),
        "subjects": ("name", "description"),
        "assignments": (
            "academic_year_id",
            "semester_id",
            "class_id",
            "subject_id",
            "teacher_id",
        ),
    }[kind]
    return {**fields, **{key: getattr(record, key) for key in keys}}


def workspace(session, teacher_id):
    resources = {
        kind: [
            output(kind, r, teacher_id)
            for r in session.scalars(
                select(model)
                .where(visible(kind, teacher_id))
                .order_by(model.created_at)
            ).all()
        ]
        for kind, model in MODELS.items()
    }
    counts = {
        kind: sum(r["is_active"] for r in rows) for kind, rows in resources.items()
    }
    assigned_subjects = select(TeachingAssignment.subject_id).where(
        TeachingAssignment.teacher_id == teacher_id,
        TeachingAssignment.is_active.is_(True),
    )
    chapters = (
        session.scalar(
            select(func.count())
            .select_from(Chapter)
            .where(
                Chapter.subject_id.in_(assigned_subjects), Chapter.is_active.is_(True)
            )
        )
        or 0
    )
    topics = (
        session.scalar(
            select(func.count())
            .select_from(LearningTopic)
            .join(Chapter)
            .where(
                Chapter.subject_id.in_(assigned_subjects), Chapter.is_active.is_(True)
            )
        )
        or 0
    )
    completed = session.scalar(
        select(CurriculumProgress.id)
        .join(
            TeachingAssignment,
            and_(
                TeachingAssignment.class_id == CurriculumProgress.class_id,
                TeachingAssignment.subject_id == CurriculumProgress.subject_id,
            ),
        )
        .where(
            TeachingAssignment.teacher_id == teacher_id,
            TeachingAssignment.is_active.is_(True),
            CurriculumProgress.is_completed.is_(True),
        )
        .limit(1)
    )
    quizzes = (
        session.scalar(
            select(func.count()).select_from(Quiz).where(Quiz.teacher_id == teacher_id)
        )
        or 0
    )
    return {
        **resources,
        "counts": {
            **counts,
            "chapters": chapters,
            "topics": topics,
            "quizzes": quizzes,
        },
        "setup": {
            **{k: bool(v) for k, v in counts.items()},
            "curriculum": bool(chapters and topics and completed),
            "quiz": bool(quizzes),
        },
    }
