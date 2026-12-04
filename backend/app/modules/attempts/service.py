from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.core.time import now
from app.modules.academics.models import TeachingAssignment
from app.modules.assessments.eligibility import open_for_entry, roster
from app.modules.assessments.models import (
    Question,
    Quiz,
    QuizSession,
    SessionParticipant,
)
from app.modules.attempts.models import Answer, Attempt
from app.modules.audit.service import audit
from app.modules.grading.service import score


def begin(db, user, session_id):
    session = db.scalar(
        select(QuizSession).where(QuizSession.id == session_id).with_for_update()
    )
    if session is None:
        raise HTTPException(404, "Assessment not found.")
    existing = db.scalar(
        select(Attempt).where(
            Attempt.session_id == session.id, Attempt.student_id == user.id
        )
    )
    if existing is not None:
        return existing
    quiz = db.get(Quiz, session.quiz_id)
    assignment = db.get(TeachingAssignment, quiz.assignment_id)
    enrollment = db.scalar(roster(assignment, user.id))
    if enrollment is None:
        raise HTTPException(404, "Assessment not found.")
    if not open_for_entry(session):
        raise HTTPException(409, "The assessment is not currently open.")
    participant = db.scalar(
        select(SessionParticipant).where(
            SessionParticipant.session_id == session.id,
            SessionParticipant.student_id == user.id,
        )
    )
    if participant is None:
        participant = SessionParticipant(
            id=uuid4(),
            session_id=session.id,
            student_id=user.id,
            classroom_id=enrollment.classroom_id,
            enrollment_id=enrollment.id,
        )
        db.add(participant)
        db.flush()
    if participant.status == "excused":
        raise HTTPException(409, "This assessment is excused.")
    attempt = Attempt(
        id=uuid4(),
        session_id=session.id,
        quiz_id=quiz.id,
        student_id=user.id,
        participant_id=participant.id,
        started_at=now(),
        deadline_at=session.closes_at,
        status="in_progress",
    )
    db.add(attempt)
    db.flush()
    audit(db, user.id, "attempt_started", attempt.id)
    return attempt


def owned_attempt(db, user, identifier, lock=False, teacher_allowed=False):
    attempt = db.get(Attempt, identifier)
    if attempt is None:
        raise HTTPException(404, "Attempt not found.")
    if attempt.student_id != user.id:
        quiz = db.get(Quiz, attempt.quiz_id)
        assignment = db.get(TeachingAssignment, quiz.assignment_id)
        if (
            not teacher_allowed
            or user.role != "teacher"
            or assignment.teacher_id != user.id
        ):
            raise HTTPException(404, "Attempt not found.")
    if lock:
        db.scalar(
            select(QuizSession)
            .where(QuizSession.id == attempt.session_id)
            .with_for_update()
        )
        attempt = db.scalar(
            select(Attempt)
            .where(Attempt.id == identifier)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    return attempt


def writable(db, user, attempt):
    session = db.get(QuizSession, attempt.session_id)
    quiz = db.get(Quiz, attempt.quiz_id)
    assignment = db.get(TeachingAssignment, quiz.assignment_id)
    return (
        attempt.status == "in_progress"
        and now() < attempt.deadline_at
        and open_for_entry(session)
        and db.scalar(roster(assignment, user.id)) is not None
    )


def save_answer(db, user, identifier, question_id, payload):
    attempt = owned_attempt(db, user, identifier, True)
    if not writable(db, user, attempt):
        raise HTTPException(
            409,
            "This attempt no longer accepts answers. Your submitted/saved work is preserved.",
        )
    question = db.get(Question, question_id)
    if question is None or question.quiz_id != attempt.quiz_id:
        raise HTTPException(404, "Question not found in this attempt.")
    answer = db.scalar(
        select(Answer).where(
            Answer.attempt_id == attempt.id, Answer.question_id == question.id
        )
    )
    if payload.expected_revision != (answer.revision if answer else 0):
        raise HTTPException(
            409,
            "Another tab saved a newer answer. Refresh before changing this choice.",
        )
    if answer is None:
        answer = Answer(
            attempt_id=attempt.id,
            quiz_id=attempt.quiz_id,
            question_id=question.id,
            revision=1,
        )
        db.add(answer)
    else:
        answer.revision += 1
    answer.option_id = payload.option_id
    answer.saved_at = now()
    db.flush()
    return answer


def score_attempt(db, attempt, session, automatic=False):
    if attempt.status != "in_progress":
        return attempt
    quiz = db.get(Quiz, attempt.quiz_id)
    questions = db.scalars(select(Question).where(Question.quiz_id == quiz.id)).all()
    if len(questions) != quiz.question_count or any(not q.approved for q in questions):
        raise ValueError("Published question integrity failure.")
    key = {q.id: q.correct_option for q in questions}
    answers = db.scalars(
        select(Answer).where(
            Answer.attempt_id == attempt.id, Answer.saved_at < attempt.deadline_at
        )
    ).all()
    answered = sum(a.option_id is not None for a in answers)
    correct = sum(
        a.option_id == key.get(a.question_id)
        for a in answers
        if a.option_id is not None
    )
    values = score(
        len(questions), correct, answered, session.max_points, session.grading_policy
    )
    for field, value in values.items():
        setattr(attempt, field, value)
    attempt.submitted_at = min(now(), attempt.deadline_at)
    attempt.status = "finalized" if automatic else "submitted"
    db.flush()
    audit(
        db,
        None if automatic else attempt.student_id,
        "attempt_finalized" if automatic else "attempt_submitted",
        attempt.id,
    )
    return attempt


def submit(db, user, identifier):
    attempt = owned_attempt(db, user, identifier, True)
    session = db.get(QuizSession, attempt.session_id)
    if session.status == "cancelled":
        raise HTTPException(409, "This assessment was cancelled.")
    if attempt.status == "in_progress":
        score_attempt(db, attempt, session, now() >= attempt.deadline_at)
    return attempt
