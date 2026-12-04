from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.quizzes.schemas import ScheduleInput
from app.modules.quizzes.service import publish


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"duration_minutes": 20, "opens_at": "9999-12-31T23:59:00Z"},
        {"schedule_mode": "immediate"},
        {"schedule_mode": "immediate", "duration_minutes": 0},
        {"schedule_mode": "immediate", "duration_minutes": 1441},
        {"schedule_mode": "immediate", "duration_minutes": 1.5},
        {"schedule_mode": "immediate", "duration_minutes": True},
        {"schedule_mode": "immediate", "duration_minutes": "20"},
        {
            "schedule_mode": "immediate",
            "duration_minutes": 20,
            "opens_at": "2030-01-01T10:00:00Z",
        },
        {
            "schedule_mode": "scheduled",
            "duration_minutes": 20,
            "opens_at": "2030-01-01T10:00:00",
        },
        {
            "schedule_mode": "scheduled",
            "duration_minutes": 20,
            "opens_at": "2030-01-01T25:00:00Z",
        },
        {
            "duration_minutes": 20,
            "opens_at": "2030-01-01T10:00:00Z",
            "closes_at": "2030-01-01T11:00:00Z",
        },
        {"opens_at": "2030-01-01T10:00:00Z", "closes_at": "2030-01-02T10:01:00Z"},
    ],
)
def test_invalid_scheduling_rejected(data):
    with pytest.raises(ValidationError):
        ScheduleInput(**data)


def setup_publish(approved=True):
    session = MagicMock()
    quiz = SimpleNamespace(id=uuid4(), question_count=1)
    session.scalars.return_value.all.return_value = [
        SimpleNamespace(
            is_approved=approved,
            options=[SimpleNamespace(is_correct=i == 0) for i in range(4)],
        )
    ]
    return session, quiz


def test_immediate_opening_uses_backend_clock_and_common_close():
    session, quiz = setup_publish()
    before = datetime.now(UTC)
    with patch("app.modules.quizzes.service.owned_quiz", return_value=quiz):
        publish(
            session,
            uuid4(),
            quiz.id,
            ScheduleInput(schedule_mode="immediate", duration_minutes=20),
        )
    assert before <= quiz.opens_at <= datetime.now(UTC)
    assert quiz.published_at == quiz.opens_at
    assert quiz.closes_at - quiz.opens_at == timedelta(minutes=20)
    assert quiz.status == "scheduled"


def test_future_timezone_and_midnight_rollover():
    session, quiz = setup_publish()
    with patch("app.modules.quizzes.service.owned_quiz", return_value=quiz):
        publish(
            session,
            uuid4(),
            quiz.id,
            ScheduleInput(
                schedule_mode="scheduled",
                duration_minutes=45,
                opens_at="2030-06-01T23:45:00-04:00",
            ),
        )
    assert quiz.opens_at.astimezone(UTC).isoformat() == "2030-06-02T03:45:00+00:00"
    assert quiz.closes_at.isoformat() == "2030-06-02T00:30:00-04:00"


def test_legacy_future_timestamps_remain_compatible():
    session, quiz = setup_publish()
    payload = ScheduleInput(
        opens_at="2030-01-01T10:00:00Z", closes_at="2030-01-01T10:30:00Z"
    )
    with patch("app.modules.quizzes.service.owned_quiz", return_value=quiz):
        publish(session, uuid4(), quiz.id, payload)
    assert quiz.closes_at == payload.closes_at


def test_past_opening_is_rejected_at_publish_time():
    session, quiz = setup_publish()
    with (
        patch("app.modules.quizzes.service.owned_quiz", return_value=quiz),
        pytest.raises(HTTPException) as error,
    ):
        publish(
            session,
            uuid4(),
            quiz.id,
            ScheduleInput(duration_minutes=20, opens_at="2000-01-01T10:00:00Z"),
        )
    assert error.value.status_code == 422
    assert not hasattr(quiz, "published_at")


def test_immediate_mode_cannot_bypass_question_approval():
    session, quiz = setup_publish(False)
    with (
        patch("app.modules.quizzes.service.owned_quiz", return_value=quiz),
        pytest.raises(HTTPException) as error,
    ):
        publish(
            session,
            uuid4(),
            quiz.id,
            ScheduleInput(schedule_mode="immediate", duration_minutes=20),
        )
    assert error.value.status_code == 409
    assert not hasattr(quiz, "opens_at")
