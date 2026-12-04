from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select

from app.core.time import now
from app.modules.assessments.models import (
    Question,
    QuizSession,
    QuizTopic,
    SessionParticipant,
)
from app.modules.assessments.queries import session_info
from app.modules.attempts.models import Answer


def original_grade(attempt):
    return {
        name: str(getattr(attempt, name))
        if name in ("earned_points", "max_points", "percentage", "grade_points")
        else getattr(attempt, name)
        for name in (
            "earned_points",
            "max_points",
            "percentage",
            "letter_grade",
            "grade_points",
            "correct_count",
            "incorrect_count",
            "unanswered_count",
        )
    }


def result_info(db, attempt):
    session = db.get(QuizSession, attempt.session_id)
    if attempt.status == "in_progress":
        return {
            "status": "pending" if now() >= attempt.deadline_at else "not_submitted",
            "release_condition": "Submit your attempt to receive your individual grade. Expired saved work finalizes automatically.",
            "closes_at": attempt.deadline_at,
        }
    questions = db.scalars(
        select(Question)
        .where(Question.quiz_id == attempt.quiz_id)
        .order_by(Question.position)
    ).all()
    selected = {
        a.question_id: a.option_id
        for a in db.scalars(
            select(Answer).where(
                Answer.attempt_id == attempt.id, Answer.saved_at < attempt.deadline_at
            )
        )
    }
    share = session.max_points / Decimal(len(questions))
    review = []
    for q in questions:
        option = selected.get(q.id)
        outcome = (
            "unanswered"
            if option is None
            else "correct"
            if option == q.correct_option
            else "incorrect"
        )
        scope = db.get(QuizTopic, q.scope_id)
        review.append(
            {
                "question_id": q.id,
                "text": q.text,
                "options": q.options,
                "selected_option": option,
                "correct_option": q.correct_option,
                "outcome": outcome,
                "earned_points": str(
                    share.quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)
                    if outcome == "correct"
                    else Decimal(0)
                ),
                "max_points": str(
                    share.quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)
                ),
                "explanation": q.explanation,
                "curriculum": scope.chapter_title
                + (" · " + scope.topic_title if scope.topic_title else ""),
            }
        )
    from app.modules.grading.effective import corrections, effective_grade

    participant = db.get(SessionParticipant, attempt.participant_id)
    effective = effective_grade(db, participant, session, attempt)
    history = [
        {
            "created_at": c.created_at,
            "reason": c.reason,
            "feedback": c.feedback,
            "earned_points": str(c.earned_points)
            if c.earned_points is not None
            else None,
            "excused": c.excused,
        }
        for c in corrections(db, participant.id)
    ]
    return {
        "original_grade": original_grade(attempt),
        "effective_grade": effective["grade"],
        "excused": effective["excused"],
        "corrections": history,
        "status": "released",
        "attempt_id": attempt.id,
        "session": session_info(db, session),
        "submitted_at": attempt.submitted_at,
        "grade": original_grade(attempt),
        "questions": review,
        "grading_policy": session.grading_policy,
    }
