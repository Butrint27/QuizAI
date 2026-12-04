from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.api.dependencies import DB, Teacher
from app.modules.ai.models import GenerationJob
from app.modules.ai.service import ACTIVE, enqueue, info
from app.modules.assessments.permissions import editable, owned_quiz
from app.modules.audit.service import audit

router = APIRouter(prefix="/api/v1", tags=["Local generation"])


class GenerationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: UUID | None = None


@router.post("/quizzes/{identifier}/generation", status_code=202)
def generate(identifier: UUID, payload: GenerationInput, db: DB, user: Teacher):
    return info(enqueue(db, user, identifier, payload.question_id))


@router.get("/quizzes/{identifier}/generation")
def jobs(identifier: UUID, db: DB, user: Teacher):
    owned_quiz(db, user.id, identifier)
    return [
        info(j)
        for j in db.scalars(
            select(GenerationJob)
            .where(GenerationJob.quiz_id == identifier)
            .order_by(GenerationJob.created_at.desc())
            .limit(20)
        )
    ]


@router.post("/generation/{identifier}/cancel")
def cancel(identifier: UUID, db: DB, user: Teacher):
    row = db.get(GenerationJob, identifier)
    if row is None:
        raise HTTPException(404, "Generation job not found.")
    owned_quiz(db, user.id, row.quiz_id, True)
    row = db.scalar(
        select(GenerationJob).where(GenerationJob.id == identifier).with_for_update()
    )
    if row.status in ACTIVE:
        row.status = "cancelled"
        row.failure_code = None
        audit(db, user.id, "generation_cancelled", row.id)
    return info(row)


@router.post("/generation/{identifier}/retry")
def retry(identifier: UUID, db: DB, user: Teacher):
    row = db.get(GenerationJob, identifier)
    if row is None:
        raise HTTPException(404, "Generation job not found.")
    quiz = editable(db, user.id, row.quiz_id)
    row = db.scalar(
        select(GenerationJob).where(GenerationJob.id == identifier).with_for_update()
    )
    if row.status not in ("failed", "cancelled") or row.attempts >= 3:
        raise HTTPException(
            409,
            "Retry is available for failed/cancelled jobs with fewer than three runs. Continue manually or create another job.",
        )
    if db.scalar(
        select(GenerationJob.id)
        .where(GenerationJob.quiz_id == quiz.id, GenerationJob.status.in_(ACTIVE))
        .limit(1)
    ):
        raise HTTPException(409, "Another job is already active.")
    row.status = "queued"
    row.failure_code = None
    row.quiz_revision = quiz.revision
    audit(db, user.id, "generation_retried", row.id)
    return info(row)
