from fastapi import HTTPException
from sqlalchemy import and_, case, func, or_, select

from app.core.time import now
from app.modules.academics.models import Enrollment, TeachingAssignment
from app.modules.assessments.eligibility import (
    active_assignments,
    open_for_entry,
    state,
)
from app.modules.assessments.models import Quiz, QuizSession, SessionParticipant
from app.modules.assessments.queries import session_info
from app.modules.attempts.models import Attempt


def eligible_assignments(user_id):
    rooms = select(Enrollment.classroom_id).where(
        Enrollment.student_id == user_id, Enrollment.status == "approved"
    )
    return active_assignments().where(TeachingAssignment.classroom_id.in_(rooms))


def session_query(user_id):
    eligible_period = (
        select(Enrollment.id)
        .join(
            TeachingAssignment,
            TeachingAssignment.classroom_id == Enrollment.classroom_id,
        )
        .where(
            TeachingAssignment.id == Quiz.assignment_id,
            Enrollment.student_id == user_id,
            Enrollment.status == "approved",
            Enrollment.approved_at < QuizSession.closes_at,
        )
        .exists()
    )
    return (
        select(QuizSession, Attempt, SessionParticipant, Quiz)
        .join(Quiz, Quiz.id == QuizSession.quiz_id)
        .outerjoin(
            Attempt,
            and_(Attempt.session_id == QuizSession.id, Attempt.student_id == user_id),
        )
        .outerjoin(
            SessionParticipant,
            and_(
                SessionParticipant.session_id == QuizSession.id,
                SessionParticipant.student_id == user_id,
            ),
        )
        .where(
            or_(
                and_(
                    Quiz.assignment_id.in_(eligible_assignments(user_id)),
                    eligible_period,
                ),
                SessionParticipant.id.is_not(None),
                Attempt.id.is_not(None),
            )
        )
    )


def available_count(db, user):
    query = session_query(user.id).where(
        Quiz.assignment_id.in_(eligible_assignments(user.id)),
        QuizSession.status == "scheduled",
        QuizSession.opens_at <= now(),
        QuizSession.closes_at > now(),
        or_(SessionParticipant.status != "excused", SessionParticipant.id.is_(None)),
        or_(Attempt.id.is_(None), Attempt.status == "in_progress"),
    )
    return db.scalar(query.with_only_columns(func.count(), maintain_column_froms=True))


def session_card(db, session, attempt, participant, quiz, eligible):
    from app.modules.grading.effective import effective_grade

    effective = (
        effective_grade(db, participant, session, attempt)
        if participant
        else {"grade": None, "excused": False, "corrected": False}
    )
    current = now()
    valid = quiz.assignment_id in eligible and (
        participant is None or participant.status != "excused"
    )
    can_enter = valid and open_for_entry(session, current) and attempt is None
    can_resume = (
        valid
        and open_for_entry(session, current)
        and attempt is not None
        and attempt.status == "in_progress"
        and current < attempt.deadline_at
    )
    if effective["excused"]:
        group = "excused"
    elif effective["grade"] is not None and (
        attempt is None or attempt.status != "in_progress"
    ):
        group = "completed"
    elif participant is not None and participant.status == "missing":
        group = "missing"
    elif can_resume:
        group = "in_progress"
    elif can_enter:
        group = "available"
    elif state(session, current) == "upcoming" and valid:
        group = "upcoming"
    elif session.status == "cancelled":
        group = "cancelled"
    elif not valid:
        group = "unavailable"
    elif session.closes_at <= current:
        group = "missing" if attempt is None else "in_progress"
    else:
        group = "unavailable"
    return {
        **session_info(db, session),
        "group": group,
        "attempt_id": attempt.id if attempt else None,
        "can_enter": can_enter,
        "can_resume": can_resume,
        "access_reason": None
        if can_enter or can_resume
        else "Submitted work is available in your grades."
        if group == "completed"
        else "Your current classroom membership does not permit entry."
        if not valid
        else "This session is not open for new entries.",
        "grade": effective["grade"],
        "corrected": effective["corrected"],
    }


def student_sessions(db, user, offset=0, limit=50):
    eligible = set(db.scalars(eligible_assignments(user.id)).all())
    current = now()
    rows = db.execute(
        session_query(user.id)
        .order_by(
            case(
                (
                    and_(
                        QuizSession.status == "scheduled",
                        QuizSession.opens_at <= current,
                        QuizSession.closes_at > current,
                    ),
                    0,
                ),
                else_=1,
            ),
            QuizSession.opens_at.desc(),
            QuizSession.id,
        )
        .offset(offset)
        .limit(limit)
    ).all()
    return [session_card(db, s, a, p, q, eligible) for s, a, p, q in rows]


def student_session(db, user, identifier):
    row = db.execute(session_query(user.id).where(QuizSession.id == identifier)).first()
    if row is None:
        raise HTTPException(404, "Assessment not found.")
    return session_card(db, *row, set(db.scalars(eligible_assignments(user.id)).all()))
