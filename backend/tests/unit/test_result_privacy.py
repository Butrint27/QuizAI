from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch
from uuid import uuid4

from app.modules.attempts.models import Attempt
from app.modules.quizzes.models import Quiz
from app.modules.results.router import attempt_result
from app.modules.results.service import released_results
from app.modules.users.models import User


def test_early_results_contain_no_score_or_correctness():
    now = datetime.now(UTC)
    attempt = Attempt(quiz_id=uuid4())
    session = MagicMock()
    session.get.return_value = Quiz(
        status="scheduled", closes_at=now + timedelta(minutes=10)
    )
    with patch("app.modules.results.router.owned_attempt", return_value=attempt):
        result = attempt_result(uuid4(), session, User(id=uuid4(), role="student"))
    assert set(result) == {"status", "release_at"}
    assert result["status"] == "locked"
    session.scalar.assert_not_called()


def test_student_results_query_scoped_and_delayed():
    user = User(id=uuid4(), role="student")
    sql = str(released_results(user).compile(compile_kwargs={"literal_binds": True}))
    assert "attempts.student_id =" in sql
    assert "results.released_at IS NOT NULL" in sql
    assert "quizzes.status = 'closed'" in sql
    assert "quizzes.closes_at <=" in sql


def test_teacher_results_query_scoped_and_delayed():
    user = User(id=uuid4(), role="teacher")
    sql = str(released_results(user).compile(compile_kwargs={"literal_binds": True}))
    assert "quizzes.teacher_id =" in sql
    assert "quizzes.status = 'closed'" in sql
