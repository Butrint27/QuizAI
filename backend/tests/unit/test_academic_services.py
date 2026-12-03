from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.modules.academics.models import Enrollment
from app.modules.academics.service import decide_enrollment, require_assignment
from app.modules.quizzes.models import Quiz
from app.modules.quizzes.schemas import QuestionInput, ScheduleInput
from app.modules.quizzes.service import owned_quiz


def test_unknown_assignment_denied():
    session = MagicMock()
    session.scalar.return_value = None
    with pytest.raises(HTTPException) as exc:
        require_assignment(session, uuid4(), uuid4())
    assert exc.value.status_code == 404


def test_enrollment_decision_requires_pending():
    session = MagicMock()
    record = Enrollment(id=uuid4(), status="approved")
    session.scalar.return_value = record
    with pytest.raises(HTTPException) as exc:
        decide_enrollment(session, uuid4(), record.id, False)
    assert exc.value.status_code == 409
    assert record.status == "approved"


def test_enrollment_approval_sets_actor_and_audit():
    session = MagicMock()
    record = Enrollment(id=uuid4(), status="pending")
    actor = uuid4()
    session.scalar.return_value = record
    assert decide_enrollment(session, actor, record.id, True) is record
    assert record.approved_by_id == actor
    assert record.approved_at.tzinfo is not None
    session.add.assert_called_once()


@pytest.mark.parametrize(
    "state", ["scheduled", "active", "finalizing", "closed", "cancelled", "generating"]
)
def test_published_or_busy_quiz_is_not_editable(state):
    session = MagicMock()
    session.scalar.return_value = Quiz(status=state)
    with pytest.raises(HTTPException) as exc:
        owned_quiz(session, uuid4(), uuid4(), editable=True)
    assert exc.value.status_code == 409


def test_four_distinct_question_options():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        QuestionInput(
            text="Question",
            explanation="Explanation",
            difficulty="easy",
            options=["A", " a ", "B", "C"],
            correct_answer_index=0,
        )


def test_timezone_required_for_publication():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ScheduleInput(opens_at="2027-01-01T10:00:00", closes_at="2027-01-01T11:00:00")


def test_teacher_cannot_reassign_question_to_unselected_curriculum():
    from unittest.mock import patch

    from app.modules.quizzes.router import edit_question
    from app.modules.users.models import User

    question = MagicMock()
    original = uuid4()
    question.chapter_id = original
    session = MagicMock()
    session.scalar.side_effect = [question, None]
    payload = QuestionInput(
        chapter_id=uuid4(),
        topic_id=uuid4(),
        text="Question?",
        explanation="Explanation",
        difficulty="easy",
        options=["A", "B", "C", "D"],
        correct_answer_index=0,
    )
    with (
        patch("app.modules.quizzes.router.owned_quiz", return_value=Quiz(id=uuid4())),
        pytest.raises(HTTPException) as error,
    ):
        edit_question(uuid4(), uuid4(), payload, session, User(id=uuid4()))
    assert error.value.status_code == 422
    assert question.chapter_id == original
