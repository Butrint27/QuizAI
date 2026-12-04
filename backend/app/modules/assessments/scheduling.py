from datetime import timedelta

from fastapi import HTTPException

from app.core.time import now, school_zone
from app.modules.academics.models import Semester


def resolve(db, assignment, payload):
    current = now()
    opening = current if payload.schedule_mode == "immediate" else payload.opens_at
    if payload.schedule_mode == "scheduled" and opening <= current:
        raise HTTPException(422, "Choose an opening time in the future.")
    try:
        closing = opening + timedelta(minutes=payload.duration_minutes)
    except OverflowError:
        raise HTTPException(
            422, "Closing date is outside the supported range."
        ) from None
    semester = db.get(Semester, assignment.semester_id)
    if (
        not semester.starts_on
        <= opening.astimezone(school_zone()).date()
        <= semester.ends_on
        or closing.astimezone(school_zone()).date() > semester.ends_on
    ):
        raise HTTPException(
            422, "Opening and closing must fall within the selected semester."
        )
    return opening, closing
