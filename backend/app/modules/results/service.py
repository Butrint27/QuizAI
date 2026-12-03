from datetime import UTC, datetime

from sqlalchemy import select

from app.modules.attempts.models import Attempt
from app.modules.quizzes.models import Quiz
from app.modules.results.models import Result
from app.modules.users.models import User


def released_results(
    user,
    quiz_id=None,
    class_id=None,
    subject_id=None,
    academic_year_id=None,
    semester_id=None,
    student_id=None,
    after=None,
    before=None,
):
    now = datetime.now(UTC)
    query = (
        select(Result, Attempt, Quiz, User)
        .select_from(Result)
        .join(Attempt, Result.attempt_id == Attempt.id)
        .join(Quiz, Attempt.quiz_id == Quiz.id)
        .join(User, User.id == Attempt.student_id)
        .where(
            Quiz.status == "closed",
            Quiz.closes_at <= now,
            Result.released_at.is_not(None),
            Result.released_at <= now,
        )
    )
    query = (
        query.where(Quiz.teacher_id == user.id)
        if user.role == "teacher"
        else query.where(Attempt.student_id == user.id)
    )
    for column, value in [
        (Quiz.id, quiz_id),
        (Quiz.class_id, class_id),
        (Quiz.subject_id, subject_id),
        (Quiz.academic_year_id, academic_year_id),
        (Quiz.semester_id, semester_id),
        (Attempt.student_id, student_id),
    ]:
        if value is not None:
            query = query.where(column == value)
    if after is not None:
        query = query.where(Quiz.closes_at >= after)
    if before is not None:
        query = query.where(Quiz.closes_at <= before)
    return query
