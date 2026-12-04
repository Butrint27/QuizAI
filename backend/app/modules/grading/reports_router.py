from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.api.dependencies import DB, Student, Teacher
from app.modules.grading.reporting import course_totals, csv_text, ledger

router = APIRouter(prefix="/api/v1", tags=["Gradebook and progress"])


def filters(
    academic_year_id: UUID | None = None,
    semester_id: UUID | None = None,
    classroom_id: UUID | None = None,
    subject_id: UUID | None = None,
    session_id: UUID | None = None,
    student_id: UUID | None = None,
    assessment_type: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
):
    if assessment_type and assessment_type not in (
        "practice",
        "quiz",
        "test",
        "midterm",
        "final",
    ):
        raise HTTPException(422, "Unknown assessment type.")
    if to_date == date.max:
        raise HTTPException(
            422, "Choose an end date before the maximum supported date."
        )
    if from_date and to_date and from_date > to_date:
        raise HTTPException(422, "Date range is reversed.")
    from app.core.time import school_zone

    return {
        "academic_year_id": academic_year_id,
        "semester_id": semester_id,
        "classroom_id": classroom_id,
        "subject_id": subject_id,
        "session_id": session_id,
        "student_id": student_id,
        "assessment_type": assessment_type,
        "from_date": datetime.combine(from_date, time.min, school_zone()).astimezone(
            UTC
        )
        if from_date
        else None,
        "to_date": datetime.combine(
            to_date + timedelta(days=1), time.min, school_zone()
        ).astimezone(UTC)
        if to_date
        else None,
    }


from typing import Annotated

from fastapi import Depends

Filter = Annotated[dict, Depends(filters)]


@router.get("/gradebook")
def gradebook(db: DB, user: Teacher, f: Filter, offset: int = Query(0, ge=0)):
    rows = ledger(db, user, f)
    return {
        "entries": rows[offset : offset + 100],
        "total": len(rows),
        "offset": offset,
        "limit": 100,
    }


@router.get("/gradebook/export")
def export(db: DB, user: Teacher, f: Filter):
    return Response(
        csv_text(ledger(db, user, f)),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="quizai-gradebook.csv"'},
    )


@router.get("/student/grades")
def grades(db: DB, user: Student, f: Filter, offset: int = Query(0, ge=0)):
    rows = ledger(db, user, f)
    return {
        "entries": rows[offset : offset + 100],
        "total": len(rows),
        "offset": offset,
        "limit": 100,
        **course_totals(rows),
    }


from app.api.dependencies import Authenticated


@router.get("/grades/filters")
def grade_filters(db: DB, user: Authenticated):
    rows = ledger(db, user, {})
    fields = {
        "academic_year_id": ("academic_year", "Academic year"),
        "semester_id": ("semester_number", "Semester"),
        "classroom_id": ("classroom_name", "Classroom"),
        "subject_id": ("subject_name", "Subject"),
        "session_id": ("title", "Assessment"),
    }
    result = {}
    for key, (label_key, _) in fields.items():
        choices = {}
        for row in rows:
            session = row["session"]
            label = str(session[label_key])
            if key in ("semester_id", "classroom_id"):
                label += " · " + session["academic_year"]
            choices[str(session["id" if key == "session_id" else key])] = label
        result[key] = [
            {"value": identifier, "label": label}
            for identifier, label in choices.items()
        ]
    students = (
        {str(row["student_id"]): row["student_name"] for row in rows}
        if user.role == "teacher"
        else {}
    )
    result["student_id"] = [
        {"value": identifier, "label": label} for identifier, label in students.items()
    ]
    return result
