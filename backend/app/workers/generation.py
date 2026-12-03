"""Durable local worker: short transactions, bounded retries and lease recovery."""

import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import and_, delete, or_, select, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.exceptions import DatabaseUnavailable
from app.db.session import get_engine, transaction
from app.modules.ai.batches import BatchFailure, GenerationInterrupted, generate_batches
from app.modules.ai.client import OllamaClient, OllamaFailure
from app.modules.ai.models import GenerationJob
from app.modules.quizzes.models import Question, QuestionOption, Quiz


def claim(worker_id: str, settings: Settings, job_id=None):
    now = datetime.now(UTC)
    with transaction() as session:
        job = session.scalar(
            select(GenerationJob)
            .where(
                or_(
                    GenerationJob.status == "pending",
                    and_(
                        GenerationJob.status == "running",
                        GenerationJob.lease_expires_at < now,
                    ),
                )
            )
            .where(GenerationJob.id == job_id if job_id is not None else True)
            .order_by(GenerationJob.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            return None
        job.status = "running"
        job.worker_id = worker_id
        job.started_at = now
        job.lease_expires_at = now + timedelta(
            seconds=max(
                settings.ollama_timeout_seconds, settings.ollama_load_timeout_seconds
            )
            + 60
        )
        # An exhausted abandoned job is claimed once more only to mark failure safely.
        exhausted = job.retry_count >= settings.ollama_retry_limit
        if not exhausted:
            job.retry_count += 1
        return {
            "id": job.id,
            "quiz_id": job.quiz_id,
            "revision": job.draft_revision,
            "config": job.configuration,
            "model": job.model_name,
            "exhausted": exhausted,
        }


def complete(claimed, worker_id, questions=None, failure=None):
    with transaction() as session:
        quiz = session.scalar(
            select(Quiz).where(Quiz.id == claimed["quiz_id"]).with_for_update()
        )
        job = session.scalar(
            select(GenerationJob)
            .where(GenerationJob.id == claimed["id"])
            .with_for_update()
        )
        if job.status != "running" or job.worker_id != worker_id:
            return
        if (
            quiz.published_at is not None
            or quiz.status != "generating"
            or quiz.draft_revision != claimed["revision"]
        ):
            job.status = "cancelled"
            job.completed_at = datetime.now(UTC)
            return
        if failure:
            job.failure_code = failure
            job.status = "failed"
            quiz.status = "under_review"
            job.completed_at = datetime.now(UTC)
            return
        target_id = claimed["config"]["target_question_id"]
        if target_id:
            question = session.get(Question, UUID(target_id))
            if question is None or question.quiz_id != quiz.id:
                job.status = "cancelled"
                quiz.status = "under_review"
                return
            targets = [question]
            session.execute(
                delete(QuestionOption).where(QuestionOption.question_id == question.id)
            )
        else:
            ids = select(Question.id).where(Question.quiz_id == quiz.id)
            session.execute(
                delete(QuestionOption).where(QuestionOption.question_id.in_(ids))
            )
            session.execute(delete(Question).where(Question.quiz_id == quiz.id))
            targets = []
        scope = {
            (s["chapter_id"], s["topic_id"]): s for s in claimed["config"]["scope"]
        }
        for position, generated in enumerate(questions):
            snapshot = scope[
                (
                    str(generated.chapter_id),
                    str(generated.topic_id) if generated.topic_id else None,
                )
            ]
            question = (
                targets[0]
                if targets
                else Question(
                    id=uuid4(),
                    quiz_id=quiz.id,
                    subject_id=quiz.subject_id,
                    position=position,
                )
            )
            question.chapter_id = generated.chapter_id
            question.topic_id = generated.topic_id
            question.chapter_title = snapshot["chapter_title"]
            question.topic_title = snapshot["topic_title"]
            question.text = generated.text
            question.explanation = generated.explanation
            question.difficulty = generated.difficulty
            question.is_approved = False
            question.generation_metadata = {
                "model": claimed["model"],
                "job_id": str(job.id),
            }
            session.add(question)
            session.flush()
            for index, option in enumerate(generated.options):
                session.add(
                    QuestionOption(
                        question_id=question.id,
                        text=option,
                        position=index,
                        is_correct=index == generated.correct_answer_index,
                    )
                )
        session.flush()
        job.status = "completed"
        job.completed_at = datetime.now(UTC)
        job.failure_code = None
        quiz.status = "under_review"


def checkpoint(claimed, worker_id, settings, progress):
    with transaction() as session:
        quiz = session.scalar(
            select(Quiz).where(Quiz.id == claimed["quiz_id"]).with_for_update()
        )
        job = session.scalar(
            select(GenerationJob)
            .where(GenerationJob.id == claimed["id"])
            .with_for_update()
        )
        if job.status != "running" or job.worker_id != worker_id:
            return False
        if (
            quiz.status != "generating"
            or quiz.published_at is not None
            or quiz.draft_revision != claimed["revision"]
        ):
            job.status = "cancelled"
            job.completed_at = datetime.now(UTC)
            return False
        job.configuration = {**job.configuration, "progress": progress}
        job.lease_expires_at = datetime.now(UTC) + timedelta(
            seconds=max(
                settings.ollama_timeout_seconds, settings.ollama_load_timeout_seconds
            )
            + 60
        )
        return True


@contextmanager
def inference_slot():
    # Session advisory lock in AUTOCOMMIT mode: one QuizAI inference worker,
    # without holding a database transaction during model loading/inference.
    try:
        with (
            get_engine()
            .connect()
            .execution_options(isolation_level="AUTOCOMMIT") as connection
        ):
            acquired = connection.scalar(text("SELECT pg_try_advisory_lock(71028)"))
            try:
                yield acquired
            finally:
                if acquired:
                    connection.execute(text("SELECT pg_advisory_unlock(71028)"))
    except SQLAlchemyError:
        raise DatabaseUnavailable(
            "The inference coordination database is unavailable."
        ) from None


def run_once(
    client: OllamaClient, worker_id: str, settings: Settings, target_job_id=None
) -> bool:
    claimed = (
        claim(worker_id, settings, job_id=target_job_id)
        if target_job_id is not None
        else claim(worker_id, settings)
    )
    if claimed is None:
        return False
    if claimed["exhausted"]:
        complete(claimed, worker_id, failure="retry_limit_reached")
        return True
    configuration = {**claimed["config"], "model": claimed["model"]}
    with transaction() as session:
        existing = (
            session.scalars(
                select(Question.text).where(Question.quiz_id == claimed["quiz_id"])
            ).all()
            if configuration["target_question_id"]
            else []
        )
    try:
        if (
            len(configuration.get("progress", {}).get("questions", []))
            < configuration["count"]
        ):
            client.warm_up(configuration["model"])
        questions = generate_batches(
            client,
            configuration,
            settings,
            lambda progress: checkpoint(claimed, worker_id, settings, progress),
            existing=existing,
            progress=configuration.get("progress"),
        )
    except GenerationInterrupted:
        return True
    except OllamaFailure as error:
        code = (
            str(error)
            if str(error)
            in {"model_load_timeout", "model_load_failed", "model_unavailable"}
            else "model_load_failed"
        )
        progress = {
            **configuration.get("progress", {"questions": [], "batch_attempts": 0}),
            "last_error": code,
        }
        checkpoint(claimed, worker_id, settings, progress)
        complete(claimed, worker_id, failure="generation_or_validation_failed")
        return True
    except (BatchFailure, ValidationError, ValueError):
        complete(claimed, worker_id, failure="generation_or_validation_failed")
        return True

    complete(claimed, worker_id, questions=questions)
    return True


def main():
    settings = Settings()
    client = OllamaClient(settings)
    worker_id = str(uuid4())
    try:
        while True:
            try:
                with inference_slot() as acquired:
                    worked = (
                        run_once(client, worker_id, settings) if acquired else False
                    )
                if not worked:
                    time.sleep(2)
            except DatabaseUnavailable:
                print("Database unavailable; worker will retry. Details withheld.")
                time.sleep(5)
    except KeyboardInterrupt:
        pass
    finally:
        client.close()


if __name__ == "__main__":
    main()
