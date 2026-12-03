from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.modules.academics.models import Enrollment
from app.modules.attempts.models import Attempt, StudentAnswer
from app.modules.quizzes.models import Question, QuestionOption, Quiz


def available(quiz, now):
    return (
        quiz.published_at is not None
        and quiz.status in ("scheduled", "active")
        and quiz.opens_at <= now < quiz.closes_at
    )


def begin_attempt(session, user, quiz_id):
    quiz = session.scalar(select(Quiz).where(Quiz.id == quiz_id).with_for_update())
    if quiz is None:
        raise HTTPException(404, "Assessment not found.")
    existing = session.scalar(
        select(Attempt).where(Attempt.quiz_id == quiz.id, Attempt.student_id == user.id)
    )
    if existing is not None:
        return existing
    now = datetime.now(UTC)
    enrollment = session.scalar(
        select(Enrollment).where(
            Enrollment.student_id == user.id,
            Enrollment.class_id == quiz.class_id,
            Enrollment.status == "approved",
        )
    )
    if user.role != "student" or enrollment is None:
        raise HTTPException(404, "Assessment not found.")
    if not available(quiz, now):
        raise HTTPException(409, "This assessment is not currently open.")
    attempt = Attempt(
        id=uuid4(),
        quiz_id=quiz.id,
        student_id=user.id,
        class_id=quiz.class_id,
        enrollment_id=enrollment.id,
        started_at=now,
        deadline_at=quiz.closes_at,
        status="in_progress",
    )
    session.add(attempt)
    session.flush()
    return attempt


def owned_attempt(session, user_id, attempt_id, lock=False):
    record = session.scalar(
        select(Attempt).where(Attempt.id == attempt_id, Attempt.student_id == user_id)
    )
    if record is None:
        raise HTTPException(404, "Attempt not found.")
    if lock:
        # All application writers lock quiz before attempt to match finalization.
        session.scalar(
            select(Quiz).where(Quiz.id == record.quiz_id).with_for_update(read=True)
        )
        record = session.scalar(
            select(Attempt)
            .where(Attempt.id == attempt_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    return record


def require_writable(attempt, quiz, now):
    if (
        attempt.status != "in_progress"
        or now >= attempt.deadline_at
        or not available(quiz, now)
    ):
        raise HTTPException(409, "This attempt no longer accepts answers.")


def save_answer(session, user_id, attempt_id, question_id, payload):
    attempt = owned_attempt(session, user_id, attempt_id, lock=True)
    quiz = session.get(Quiz, attempt.quiz_id)
    require_writable(attempt, quiz, datetime.now(UTC))
    question = session.scalar(
        select(Question).where(Question.id == question_id, Question.quiz_id == quiz.id)
    )
    if question is None:
        raise HTTPException(404, "Question not found.")
    if payload.selected_option_id:
        option = session.get(QuestionOption, payload.selected_option_id)
        if option is None or option.question_id != question.id:
            raise HTTPException(422, "Option does not belong to this question.")
    answer = session.scalar(
        select(StudentAnswer).where(
            StudentAnswer.attempt_id == attempt.id,
            StudentAnswer.question_id == question.id,
        )
    )
    if payload.expected_revision != (answer.revision if answer else 0):
        raise HTTPException(409, "A newer answer exists. Refresh before changing it.")
    if answer is None:
        answer = StudentAnswer(
            attempt_id=attempt.id, quiz_id=quiz.id, question_id=question.id, revision=1
        )
        session.add(answer)
    else:
        answer.revision += 1
    answer.selected_option_id = payload.selected_option_id
    answer.saved_at = datetime.now(UTC)
    session.flush()
    return answer


def submit(session, user_id, attempt_id):
    attempt = owned_attempt(session, user_id, attempt_id, lock=True)
    if attempt.status == "in_progress":
        attempt.status = "submitted"
        attempt.submitted_at = min(datetime.now(UTC), attempt.deadline_at)
        session.flush()
    return attempt
