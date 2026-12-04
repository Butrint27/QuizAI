from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.dependencies import DB, Authenticated, Student
from app.core.time import now
from app.modules.assessments.models import Question, QuizSession
from app.modules.assessments.queries import session_info
from app.modules.attempts.models import Answer
from app.modules.attempts.queries import result_info
from app.modules.attempts.service import (
    begin,
    owned_attempt,
    save_answer,
    submit,
    writable,
)

router = APIRouter(prefix="/api/v1", tags=["Student participation"])


class AnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    option_id: Literal["A", "B", "C", "D"] | None
    expected_revision: int = Field(ge=0, strict=True)


@router.post("/student/sessions/{identifier}/attempts")
def start(identifier: UUID, db: DB, user: Student):
    row = begin(db, user, identifier)
    return {"id": row.id, "status": row.status, "deadline_at": row.deadline_at}


@router.get("/attempts/{identifier}")
def detail(identifier: UUID, db: DB, user: Student):
    attempt = owned_attempt(db, user, identifier)
    session = db.get(QuizSession, attempt.session_id)
    return {
        "id": attempt.id,
        "session": session_info(db, session),
        "status": attempt.status,
        "started_at": attempt.started_at,
        "deadline_at": attempt.deadline_at,
        "server_now": now(),
        "can_answer": writable(db, user, attempt),
        "questions": [
            {"id": q.id, "text": q.text, "options": q.options}
            for q in db.scalars(
                select(Question)
                .where(Question.quiz_id == attempt.quiz_id)
                .order_by(Question.position)
            )
        ],
        "answers": [
            {
                "question_id": a.question_id,
                "option_id": a.option_id,
                "revision": a.revision,
            }
            for a in db.scalars(select(Answer).where(Answer.attempt_id == attempt.id))
        ],
    }


@router.put("/attempts/{identifier}/answers/{question_id}")
def answer(
    identifier: UUID, question_id: UUID, payload: AnswerInput, db: DB, user: Student
):
    a = save_answer(db, user, identifier, question_id, payload)
    return {
        "question_id": a.question_id,
        "option_id": a.option_id,
        "revision": a.revision,
    }


@router.post("/attempts/{identifier}/submit")
def submission(identifier: UUID, db: DB, user: Student):
    attempt = submit(db, user, identifier)
    return {
        "attempt_id": attempt.id,
        "result_url": f"/api/v1/attempts/{attempt.id}/result",
        "result": result_info(db, attempt),
    }


@router.get("/attempts/{identifier}/result")
def result(identifier: UUID, db: DB, user: Authenticated):
    return result_info(db, owned_attempt(db, user, identifier, teacher_allowed=True))


@router.get("/student/sessions")
def listings(db: DB, user: Student, offset: int = 0):
    from fastapi import HTTPException

    from app.modules.attempts.listing import student_sessions

    if offset < 0:
        raise HTTPException(422, "Offset must not be negative.")
    return student_sessions(db, user, offset)


@router.get("/student/sessions/{identifier}")
def student_detail(identifier: UUID, db: DB, user: Student):
    from app.modules.attempts.listing import student_session

    return student_session(db, user, identifier)
