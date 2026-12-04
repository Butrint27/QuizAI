from sqlalchemy import select

from app.modules.academics.models import TeachingAssignment
from app.modules.assessments.eligibility import roster
from app.modules.assessments.models import Quiz, SessionParticipant
from app.modules.assessments.queries import session_info
from app.modules.attempts.models import Attempt
from app.modules.auth.models import User
from app.modules.grading.effective import effective_grade


def monitor(db, session):
    quiz = db.get(Quiz, session.quiz_id)
    assignment = db.get(TeachingAssignment, quiz.assignment_id)
    eligible = {e.student_id for e in db.scalars(roster(assignment))}
    participants = db.execute(
        select(SessionParticipant, User)
        .join(User, User.id == SessionParticipant.student_id)
        .where(SessionParticipant.session_id == session.id)
    ).all()
    attempts = {
        a.student_id: a
        for a in db.scalars(select(Attempt).where(Attempt.session_id == session.id))
    }
    historical = {p.student_id for p, _ in participants if p.status != "excused"}
    display_eligible = (
        historical if session.status in ("closed", "archived") else eligible
    )
    rows = []
    for participant, user in participants:
        attempt = attempts.get(user.id)
        effective = effective_grade(db, participant, session, attempt)
        rows.append(
            {
                "id": participant.id,
                "student_id": user.id,
                "student_name": user.first_name + " " + user.last_name,
                "currently_eligible": user.id in eligible,
                "status": "excused"
                if effective["excused"]
                else "corrected"
                if effective["corrected"] and effective["grade"]
                else attempt.status
                if attempt
                else participant.status,
                "attempt_id": attempt.id if attempt else None,
                **effective,
            }
        )
    return {
        **session_info(db, session),
        "current_eligible_count": len(eligible),
        "eligible_count": len(display_eligible),
        "not_started": len(eligible - set(attempts)),
        "participating": sum(a.status == "in_progress" for a in attempts.values()),
        "submitted_count": sum(a.status != "in_progress" for a in attempts.values()),
        "participants": rows,
    }
