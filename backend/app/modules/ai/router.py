import json
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.core.config import Settings
from app.modules.academics.models import SchoolClass, Subject
from app.modules.academics.router import DB, Teacher, fields
from app.modules.ai.models import GenerationJob
from app.modules.quizzes.models import Question, QuizTopic
from app.modules.quizzes.service import owned_quiz

router = APIRouter(prefix="/api/v1/ai", tags=["Question generation"])


class GenerateInput(BaseModel):
    question_id: UUID | None = None


@router.post("/quizzes/{quiz_id}/jobs", status_code=202)
def generate(quiz_id: UUID, payload: GenerateInput, session: DB, user: Teacher):
    quiz = owned_quiz(session, user.id, quiz_id, editable=True)
    target = session.get(Question, payload.question_id) if payload.question_id else None
    if payload.question_id and (target is None or target.quiz_id != quiz.id):
        raise HTTPException(404, "Question not found.")
    topics = session.scalars(
        select(QuizTopic).where(QuizTopic.quiz_id == quiz.id)
    ).all()
    if target is not None:
        topics = [
            item
            for item in topics
            if item.chapter_id == target.chapter_id and item.topic_id == target.topic_id
        ]
    if not topics:
        raise HTTPException(422, "Select curriculum before generating questions.")
    school_class = session.get(SchoolClass, quiz.class_id)
    subject = session.get(Subject, quiz.subject_id)
    config = {
        "subject": subject.name,
        "grade_level": school_class.grade_level,
        "difficulty": quiz.difficulty,
        "language": "Albanian" if quiz.language == "sq" else "English",
        "language_code": quiz.language,
        "count": 1 if target else quiz.question_count,
        "target_question_id": str(target.id) if target else None,
        "scope": [
            {
                "chapter_id": str(t.chapter_id),
                "topic_id": str(t.topic_id) if t.topic_id else None,
                "chapter_title": t.chapter_title,
                "topic_title": t.topic_title,
            }
            for t in topics
        ],
    }
    if (
        len(json.dumps(config, ensure_ascii=False).encode())
        > Settings().ollama_context_size * 3
    ):
        raise HTTPException(
            422, "Select a smaller curriculum scope for the configured model context."
        )
    quiz.draft_revision += 1
    quiz.status = "generating"
    job = GenerationJob(
        id=uuid4(),
        quiz_id=quiz.id,
        requested_by_id=user.id,
        configuration=config,
        model_name=Settings().ollama_model,
        draft_revision=quiz.draft_revision,
    )
    session.add(job)
    session.flush()
    return fields(job, "id", "status")


@router.get("/jobs/{job_id}")
def job_status(job_id: UUID, session: DB, user: Teacher):
    job = session.scalar(
        select(GenerationJob).where(
            GenerationJob.id == job_id, GenerationJob.requested_by_id == user.id
        )
    )
    if job is None:
        raise HTTPException(404, "Generation job not found.")
    return {
        **progress_fields(job),
        **fields(
            job,
            "id",
            "quiz_id",
            "status",
            "retry_count",
            "failure_code",
            "started_at",
            "completed_at",
        ),
    }


@router.get("/quizzes/{quiz_id}/jobs")
def quiz_jobs(quiz_id: UUID, session: DB, user: Teacher):
    owned_quiz(session, user.id, quiz_id)
    return [
        {
            **fields(job, "id", "status", "retry_count", "failure_code"),
            **progress_fields(job),
        }
        for job in session.scalars(
            select(GenerationJob)
            .where(GenerationJob.quiz_id == quiz_id)
            .order_by(GenerationJob.created_at.desc())
            .limit(10)
        )
    ]


def progress_fields(job):
    progress = job.configuration.get("progress", {})
    return {
        "completed_questions": len(progress.get("questions", [])),
        "requested_questions": job.configuration["count"],
        "last_batch_error": progress.get("last_error"),
    }


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry(job_id: UUID, session: DB, user: Teacher):
    existing = session.get(GenerationJob, job_id)
    if existing is None or existing.requested_by_id != user.id:
        raise HTTPException(404, "Generation job not found.")
    quiz = owned_quiz(session, user.id, existing.quiz_id, editable=True)
    job = session.scalar(
        select(GenerationJob).where(GenerationJob.id == job_id).with_for_update()
    )
    if job.status != "failed" or quiz.draft_revision != job.draft_revision:
        raise HTTPException(
            409, "This job cannot resume after draft changes or while running."
        )
    progress = {**job.configuration.get("progress", {}), "batch_attempts": 0}
    quiz.draft_revision += 1
    quiz.status = "generating"
    job.draft_revision = quiz.draft_revision
    job.configuration = {**job.configuration, "progress": progress}
    job.status = "pending"
    job.retry_count = 0
    job.failure_code = None
    job.completed_at = None
    job.worker_id = None
    job.lease_expires_at = None
    session.flush()
    return {**fields(job, "id", "status"), **progress_fields(job)}
