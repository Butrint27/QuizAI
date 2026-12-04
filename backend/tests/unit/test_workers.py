from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from app.modules.ai.models import GenerationJob
from app.modules.attempts.models import Attempt, StudentAnswer
from app.modules.quizzes.models import Quiz
from app.workers import finalization, generation


def context_for(session):
    @contextmanager
    def transaction():
        yield session

    return transaction


def test_finalization_scores_saved_answers_once():
    session = MagicMock()
    quiz = Quiz(
        id=uuid4(), status="scheduled", question_count=2, max_points=Decimal("10.00")
    )
    attempt = Attempt(
        id=uuid4(),
        status="in_progress",
        deadline_at=datetime.now(UTC) - timedelta(minutes=1),
        submitted_at=None,
    )
    q1, q2, o1, o2 = uuid4(), uuid4(), uuid4(), uuid4()
    answers = [
        StudentAnswer(question_id=q1, selected_option_id=o1),
        StudentAnswer(question_id=q2, selected_option_id=None),
    ]
    session.scalar.side_effect = [quiz, None]
    session.execute.return_value.all.return_value = [(q1, o1), (q2, o2)]
    session.scalars.return_value.all.side_effect = [[attempt], answers]
    with patch("app.workers.finalization.transaction", context_for(session)):
        assert finalization.run_once()
    result = session.add.call_args.args[0]
    assert result.earned_points == Decimal("5.00")
    assert result.unanswered_count == 1
    assert attempt.status == "finalized"
    assert quiz.status == "closed"
    assert attempt.submitted_at == attempt.deadline_at
    # A retry that encounters an existing result must never create another one.
    session.reset_mock()
    quiz.status = "finalizing"
    session.scalar.side_effect = [quiz, result]
    session.scalars.return_value.all.side_effect = [[attempt]]
    session.execute.return_value.all.return_value = [(q1, o1), (q2, o2)]
    with patch("app.workers.finalization.transaction", context_for(session)):
        assert finalization.run_once()
    session.add.assert_not_called()


def test_stale_generation_never_overwrites_teacher_work():
    session = MagicMock()
    quiz = Quiz(status="under_review", draft_revision=5)
    job = GenerationJob(status="running", worker_id="worker")
    session.scalar.side_effect = [quiz, job]
    with patch("app.workers.generation.transaction", context_for(session)):
        generation.complete(
            {"quiz_id": uuid4(), "id": uuid4(), "revision": 4}, "worker", questions=[]
        )
    assert job.status == "cancelled"
    session.add.assert_not_called()
    session.execute.assert_not_called()


def test_generation_retries_are_bounded():
    session = MagicMock()
    quiz = Quiz(status="generating", draft_revision=1)
    job = GenerationJob(status="running", worker_id="worker", retry_count=3)
    session.scalar.side_effect = [quiz, job]
    with patch("app.workers.generation.transaction", context_for(session)):
        generation.complete(
            {"quiz_id": uuid4(), "id": uuid4(), "revision": 1},
            "worker",
            failure="validation_failed",
        )
    assert job.status == "failed"
    assert quiz.status == "under_review"


def test_no_database_transaction_during_ollama_call(settings):
    active = False

    @contextmanager
    def transaction():
        nonlocal active
        active = True
        try:
            yield MagicMock()
        finally:
            active = False

    client = MagicMock()

    def infer(*args):
        assert not active
        raise generation.OllamaFailure("timeout")

    client.generate.side_effect = infer
    claimed = {
        "id": uuid4(),
        "quiz_id": uuid4(),
        "revision": 1,
        "model": "local",
        "exhausted": False,
        "config": {"count": 1, "scope": [], "target_question_id": None},
    }
    with (
        patch("app.workers.generation.claim", return_value=claimed),
        patch("app.workers.generation.transaction", transaction),
        patch("app.workers.generation.complete") as complete,
        patch("app.workers.generation.checkpoint", return_value=True),
    ):
        assert generation.run_once(client, "worker", settings)
    assert complete.call_args.kwargs["failure"] == "generation_or_validation_failed"


@pytest.mark.parametrize("retries", [0, 2, 3])
def test_claim_recovers_work_with_bounded_retries_and_a_lease(settings, retries):
    session = MagicMock()
    job = GenerationJob(
        id=uuid4(),
        quiz_id=uuid4(),
        status="running",
        worker_id="old-worker",
        draft_revision=7,
        retry_count=retries,
        configuration={"count": 1},
        model_name="local",
        lease_expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    session.scalar.return_value = job
    before = datetime.now(UTC)
    with patch("app.workers.generation.transaction", context_for(session)):
        claimed = generation.claim("new-worker", settings)
    assert claimed["id"] == job.id
    assert claimed["revision"] == 7
    assert claimed["exhausted"] is (retries >= settings.ollama_retry_limit)
    assert job.retry_count == min(retries + 1, settings.ollama_retry_limit)
    assert job.worker_id == "new-worker" and job.status == "running"
    assert job.lease_expires_at > before + timedelta(seconds=180)
    sql = str(session.scalar.call_args.args[0].compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE SKIP LOCKED" in sql
    assert "lease_expires_at <" in sql


def test_inference_lock_is_released_after_processing_error():
    connection = MagicMock()
    engine = MagicMock()
    engine.connect.return_value.execution_options.return_value.__enter__.return_value = connection
    connection.scalar.return_value = True
    with (
        patch("app.workers.generation.get_engine", return_value=engine),
        pytest.raises(RuntimeError, match="interrupted"),
        generation.inference_slot() as acquired,
    ):
        assert acquired
        raise RuntimeError("interrupted")
    engine.connect.return_value.execution_options.assert_called_once_with(
        isolation_level="AUTOCOMMIT"
    )
    assert "pg_try_advisory_lock" in str(connection.scalar.call_args.args[0])
    assert "pg_advisory_unlock" in str(connection.execute.call_args.args[0])
