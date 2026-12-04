"""One correction projection shared by reports, student results and live monitoring."""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select

from app.modules.grading.models import GradeCorrection
from app.modules.grading.service import classify


def corrections(db, participant_id):
    return db.scalars(
        select(GradeCorrection)
        .where(GradeCorrection.participant_id == participant_id)
        .order_by(GradeCorrection.created_at, GradeCorrection.id)
    ).all()


def effective_grade(db, participant, session, attempt=None, changes=None):
    from app.modules.attempts.queries import original_grade

    changes = corrections(db, participant.id) if changes is None else changes
    original = (
        original_grade(attempt) if attempt and attempt.status != "in_progress" else None
    )
    latest = changes[-1] if changes else None
    if latest is None:
        return {
            "grade": original,
            "excused": participant.status == "excused",
            "corrected": False,
        }
    if latest.excused:
        return {"grade": None, "excused": True, "corrected": True}
    if latest.earned_points is None:
        return {"grade": original, "excused": False, "corrected": True}
    earned = latest.earned_points
    maximum = session.max_points
    letter, points = classify(earned, maximum, session.grading_policy)
    grade = {
        "earned_points": str(earned),
        "max_points": str(maximum),
        "percentage": str(
            (earned * 100 / maximum).quantize(
                Decimal(".000001"), rounding=ROUND_HALF_UP
            )
        ),
        "letter_grade": letter,
        "grade_points": str(points),
    }
    return {"grade": grade, "excused": False, "corrected": True}
