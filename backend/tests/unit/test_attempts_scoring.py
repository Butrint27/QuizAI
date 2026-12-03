from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.modules.attempts.models import Attempt
from app.modules.attempts.scoring import calculate_score
from app.modules.attempts.service import require_writable, submit
from app.modules.quizzes.models import Quiz
from app.modules.results.export import csv_text


def test_reference_scoring_formula():
    score = calculate_score(20, 17, 20, Decimal("10.00"))
    assert score.earned_points == Decimal("8.50")
    assert score.accuracy == Decimal("85.00")
    assert score.incorrect_count == 3
    assert score.unanswered_count == 0


def test_final_rounding_and_unanswered():
    score = calculate_score(3, 1, 2, Decimal("10.00"))
    assert score.earned_points == Decimal("3.33")
    assert score.unanswered_count == 1
    assert score.incorrect_count == 1


@pytest.mark.parametrize(
    "args",
    [
        (0, 0, 0, Decimal(10)),
        (5, 6, 5, Decimal(10)),
        (5, 2, 1, Decimal(10)),
        (5, 1, 5, 10.0),
        (5, 1, 5, Decimal(-1)),
    ],
)
def test_invalid_scoring_inputs(args):
    with pytest.raises(ValueError):
        calculate_score(*args)


@pytest.mark.parametrize(
    "state,expired", [("submitted", False), ("finalized", False), ("in_progress", True)]
)
def test_answers_locked_after_submit_or_deadline(state, expired):
    now = datetime.now(UTC)
    quiz = Quiz(
        status="scheduled",
        published_at=now - timedelta(hours=1),
        opens_at=now - timedelta(minutes=10),
        closes_at=now + timedelta(minutes=10),
    )
    attempt = Attempt(
        status=state,
        deadline_at=now - timedelta(seconds=1) if expired else quiz.closes_at,
    )
    with pytest.raises(HTTPException) as exc:
        require_writable(attempt, quiz, now)
    assert exc.value.status_code == 409


def test_submit_idempotent():
    session = MagicMock()
    now = datetime.now(UTC)
    attempt = Attempt(status="in_progress", deadline_at=now + timedelta(minutes=10))
    with patch("app.modules.attempts.service.owned_attempt", return_value=attempt):
        submit(session, uuid4(), uuid4())
        submitted = attempt.submitted_at
        submit(session, uuid4(), uuid4())
    assert attempt.status == "submitted"
    assert attempt.submitted_at == submitted
    session.flush.assert_called_once()


@pytest.mark.parametrize("text", ["=SUM(A1:A2)", " +123", "@cmd", "-formula"])
def test_csv_formula_injection(text):
    output = csv_text([{"student": text, "assessment": "History"}])
    assert "'" + text in output
