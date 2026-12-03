from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.modules.academics.models import Enrollment
from app.modules.academics.router import DB, Authenticated, fields
from app.modules.attempts.models import Attempt, StudentAnswer
from app.modules.attempts.service import (
    begin_attempt,
    owned_attempt,
    save_answer,
    submit,
)
from app.modules.quizzes.models import Question, Quiz

router = APIRouter(prefix="/api/v1", tags=["Student assessments"])


@router.get("/student/quizzes")
def discover(session: DB, user: Authenticated):
    classes = select(Enrollment.class_id).where(
        Enrollment.student_id == user.id, Enrollment.status == "approved"
    )
    own = select(Attempt.quiz_id).where(Attempt.student_id == user.id)
    quizzes = session.scalars(
        select(Quiz)
        .where(
            (Quiz.class_id.in_(classes)) | (Quiz.id.in_(own)),
            Quiz.published_at.is_not(None),
        )
        .order_by(Quiz.opens_at.desc())
        .limit(100)
    )
    attempts = {
        a.quiz_id: a
        for a in session.scalars(select(Attempt).where(Attempt.student_id == user.id))
    }
    return [
        {
            **fields(
                q,
                "id",
                "title",
                "subject_id",
                "class_id",
                "question_count",
                "opens_at",
                "closes_at",
                "status",
            ),
            "attempt_id": attempts[q.id].id if q.id in attempts else None,
        }
        for q in quizzes
    ]


@router.post("/quizzes/{quiz_id}/attempts")
def start(quiz_id: UUID, session: DB, user: Authenticated):
    return fields(begin_attempt(session, user, quiz_id), "id", "status", "deadline_at")


@router.get("/attempts/{attempt_id}")
def attempt_detail(attempt_id: UUID, session: DB, user: Authenticated):
    attempt = owned_attempt(session, user.id, attempt_id)
    quiz = session.get(Quiz, attempt.quiz_id)
    now = datetime.now(UTC)
    # Deliberately whitelist student fields; never serialize ORM question/options.
    questions = session.scalars(
        select(Question)
        .where(Question.quiz_id == quiz.id)
        .options(selectinload(Question.options))
        .order_by(Question.position)
    )
    answers = session.scalars(
        select(StudentAnswer).where(StudentAnswer.attempt_id == attempt.id)
    )
    return {
        **fields(attempt, "id", "quiz_id", "status", "started_at", "deadline_at"),
        "title": quiz.title,
        "server_now": now,
        "release_at": quiz.closes_at,
        "questions": [
            {
                **fields(q, "id", "text", "position"),
                "options": [fields(o, "id", "text", "position") for o in q.options],
            }
            for q in questions
        ],
        "answers": [
            fields(a, "question_id", "selected_option_id", "revision") for a in answers
        ],
    }


class AnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected_option_id: UUID | None
    expected_revision: int = Field(ge=0)


@router.put("/attempts/{attempt_id}/answers/{question_id}")
def answer(
    attempt_id: UUID,
    question_id: UUID,
    payload: AnswerInput,
    session: DB,
    user: Authenticated,
):
    return fields(
        save_answer(session, user.id, attempt_id, question_id, payload),
        "question_id",
        "selected_option_id",
        "revision",
        "saved_at",
    )


@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: UUID, session: DB, user: Authenticated):
    attempt = submit(session, user.id, attempt_id)
    quiz = session.get(Quiz, attempt.quiz_id)
    return {
        "status": attempt.status,
        "release_at": quiz.closes_at,
        "message": "Your answers have been recorded. Results remain locked until the assessment closes and finalization succeeds.",
    }
