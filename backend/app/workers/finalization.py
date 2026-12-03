"""Deterministic, retry-safe finalization; does not depend on Ollama."""

import time
from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.exceptions import DatabaseUnavailable
from app.db.session import transaction
from app.modules.attempts.models import Attempt, StudentAnswer
from app.modules.attempts.scoring import calculate_score
from app.modules.quizzes.models import Question, QuestionOption, Quiz
from app.modules.results.models import Result


def run_once(target_quiz_id=None) -> bool:
    now = datetime.now(UTC)
    with transaction() as session:
        quiz = session.scalar(
            select(Quiz)
            .where(
                Quiz.status.in_(["scheduled", "active", "finalizing"]),
                Quiz.published_at.is_not(None),
                Quiz.closes_at <= now,
            )
            .where(Quiz.id == target_quiz_id if target_quiz_id is not None else True)
            .order_by(Quiz.closes_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if quiz is None:
            return False
        quiz.status = "finalizing"
        correct_options = dict(
            session.execute(
                select(QuestionOption.question_id, QuestionOption.id)
                .join(Question)
                .where(Question.quiz_id == quiz.id, QuestionOption.is_correct.is_(True))
            ).all()
        )
        total = len(correct_options)
        if total != quiz.question_count:
            raise ValueError("Published assessment integrity failure.")
        attempts = session.scalars(
            select(Attempt).where(Attempt.quiz_id == quiz.id).with_for_update()
        ).all()
        for attempt in attempts:
            result = session.scalar(
                select(Result).where(Result.attempt_id == attempt.id)
            )
            if result is None:
                answers = session.scalars(
                    select(StudentAnswer).where(
                        StudentAnswer.attempt_id == attempt.id,
                        StudentAnswer.saved_at < attempt.deadline_at,
                    )
                ).all()
                answered = sum(a.selected_option_id is not None for a in answers)
                correct = sum(
                    a.selected_option_id == correct_options.get(a.question_id)
                    for a in answers
                    if a.selected_option_id is not None
                )
                score = calculate_score(total, correct, answered, quiz.max_points)
                session.add(
                    Result(
                        attempt_id=attempt.id,
                        **asdict(score),
                        calculated_at=now,
                        released_at=now,
                    )
                )
            attempt.status = "finalized"
            if attempt.submitted_at is None:
                attempt.submitted_at = attempt.deadline_at
            attempt.finalized_at = now
        quiz.status = "closed"
        quiz.finalized_at = now
    return True


def main():
    try:
        while True:
            try:
                if not run_once():
                    time.sleep(2)
            except (DatabaseUnavailable, ValueError):
                print(
                    "Finalization unavailable or assessment integrity check failed; retrying. Details withheld."
                )
                time.sleep(5)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
