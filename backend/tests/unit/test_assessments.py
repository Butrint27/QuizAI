from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.assessments.eligibility import state
from app.modules.assessments.schemas import Publish, QuestionInput, Reopen


def test_immediate_publication_cannot_supply_clock():
    with pytest.raises(ValidationError):
        Publish(
            request_id=uuid4(),
            schedule_mode="immediate",
            duration_minutes=20,
            opens_at=datetime.now(UTC),
        )


@pytest.mark.parametrize("duration", [0, 1441, 1.5, True])
def test_invalid_durations(duration):
    with pytest.raises(ValidationError):
        Publish(request_id=uuid4(), duration_minutes=duration)


def test_scheduled_timestamp_must_be_aware():
    with pytest.raises(ValidationError):
        Publish(
            request_id=uuid4(),
            schedule_mode="scheduled",
            duration_minutes=20,
            opens_at="2027-01-01T12:00:00",
        )


def test_four_distinct_stable_options_required():
    args = {
        "scope_id": uuid4(),
        "text": "Which answer is correct?",
        "options": [{"id": id, "text": "Repeated"} for id in "ABCD"],
        "correct_option": "A",
        "explanation": "An explanation.",
    }
    with pytest.raises(ValidationError):
        QuestionInput(**args)
    args["options"] = [{"id": id, "text": "Answer " + id} for id in "ABCD"]
    assert len(QuestionInput(**args).options) == 4


def test_session_open_inclusive_and_deadline_exclusive():
    start = datetime.now(UTC)
    s = SimpleNamespace(
        status="scheduled", opens_at=start, closes_at=start + timedelta(minutes=1)
    )
    assert state(s, start) == "active" and state(s, s.closes_at) == "finalizing"


def test_retake_credit_is_explicit_and_disclosure_acknowledged():
    with pytest.raises(ValidationError):
        Reopen(
            request_id=uuid4(), duration_minutes=20, acknowledge_reused_answers=False
        )
    assert (
        Reopen(
            request_id=uuid4(), duration_minutes=20, acknowledge_reused_answers=True
        ).counts_for_credit
        is False
    )
