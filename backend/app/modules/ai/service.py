from fastapi import HTTPException
from sqlalchemy import func, select

from app.core.config import Settings
from app.modules.ai.models import GenerationJob
from app.modules.assessments.models import Question
from app.modules.assessments.permissions import editable
from app.modules.audit.service import audit

ACTIVE = ("queued", "loading", "generating", "validating")


def enqueue(db, user, quiz_id, question_id=None):
    quiz = editable(db, user.id, quiz_id)
    if db.scalar(
        select(GenerationJob.id)
        .where(GenerationJob.quiz_id == quiz_id, GenerationJob.status.in_(ACTIVE))
        .limit(1)
    ):
        raise HTTPException(409, "Finish or cancel the current generation job first.")
    question = db.get(Question, question_id) if question_id else None
    if question_id and (question is None or question.quiz_id != quiz_id):
        raise HTTPException(404, "Question not found.")
    target = (
        1
        if question
        else max(
            0,
            quiz.question_count
            - db.scalar(
                select(func.count())
                .select_from(Question)
                .where(Question.quiz_id == quiz_id)
            ),
        )
    )
    if target == 0:
        raise HTTPException(
            409,
            "The requested question count is already present. Regenerate one question or remove a draft question first.",
        )
    if (
        db.scalar(
            select(func.count())
            .select_from(GenerationJob)
            .where(GenerationJob.status.in_(ACTIVE))
        )
        >= 5
    ):
        raise HTTPException(
            429,
            "The local generation queue is full. Retry after a current job finishes.",
        )
    row = GenerationJob(
        quiz_id=quiz_id,
        question_id=question_id,
        target_count=target,
        quiz_revision=quiz.revision,
        configuration={
            "model": Settings().ollama_model,
            "language": "English",
            "batch_size": 1,
        },
    )
    db.add(row)
    db.flush()
    audit(db, user.id, "generation_queued", row.id)
    return row


def info(row):
    return {
        key: getattr(row, key)
        for key in (
            "id",
            "quiz_id",
            "question_id",
            "status",
            "attempts",
            "completed_count",
            "target_count",
            "failure_code",
            "created_at",
            "updated_at",
        )
    }
