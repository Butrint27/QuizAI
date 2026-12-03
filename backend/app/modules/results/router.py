from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select

from app.modules.academics.models import Enrollment
from app.modules.academics.router import DB, Authenticated, Teacher, fields
from app.modules.attempts.models import Attempt
from app.modules.attempts.service import owned_attempt
from app.modules.quizzes.models import Quiz
from app.modules.quizzes.service import owned_quiz
from app.modules.results.export import csv_text
from app.modules.results.models import Result
from app.modules.results.service import released_results
from app.modules.users.models import User

router = APIRouter(prefix="/api/v1", tags=["Academic results"])
RESULT_FIELDS = (
    "correct_count",
    "incorrect_count",
    "unanswered_count",
    "total_questions",
    "accuracy",
    "earned_points",
    "max_points",
)


class Filters:
    def __init__(
        self,
        quiz_id: UUID | None = None,
        class_id: UUID | None = None,
        subject_id: UUID | None = None,
        academic_year_id: UUID | None = None,
        semester_id: UUID | None = None,
        student_id: UUID | None = None,
        after: datetime | None = None,
        before: datetime | None = None,
    ):
        if any(d is not None and d.tzinfo is None for d in (after, before)):
            raise HTTPException(422, "Date filters must include a timezone.")
        if after is not None and before is not None and before < after:
            raise HTTPException(422, "The date range end must be after its start.")
        self.values = locals().copy()
        del self.values["self"]


@router.get("/attempts/{attempt_id}/result")
def attempt_result(attempt_id: UUID, session: DB, user: Authenticated):
    attempt = owned_attempt(session, user.id, attempt_id)
    quiz = session.get(Quiz, attempt.quiz_id)
    now = datetime.now(UTC)
    if quiz.status != "closed" or now < quiz.closes_at:
        return {"status": "locked", "release_at": quiz.closes_at}
    result = session.scalar(
        select(Result).where(
            Result.attempt_id == attempt.id,
            Result.released_at.is_not(None),
            Result.released_at <= now,
        )
    )
    if result is None:
        return {"status": "pending", "release_at": quiz.closes_at}
    return {"status": "released", **fields(result, *RESULT_FIELDS)}


@router.get("/results")
def list_results(
    session: DB,
    user: Authenticated,
    filters: Annotated[Filters, Depends()],
    sort: Literal["highest", "lowest", "name", "date", "points"] = "date",
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    orders = {
        "highest": Result.accuracy.desc(),
        "lowest": Result.accuracy,
        "name": User.last_name,
        "date": Quiz.closes_at.desc(),
        "points": Result.earned_points.desc(),
    }
    query = (
        released_results(user, **filters.values)
        .order_by(orders[sort], Result.id)
        .offset(offset)
        .limit(limit)
    )
    rows = session.execute(query).all()
    return [
        {
            **fields(r, "id", *RESULT_FIELDS),
            "attempt_id": a.id,
            "quiz_id": q.id,
            "class_id": q.class_id,
            "subject_id": q.subject_id,
            "student_id": u.id,
            "student": u.first_name + " " + u.last_name,
            "assessment": q.title,
            "closed_at": q.closes_at,
        }
        for r, a, q, u in rows
    ]


@router.get("/results/export")
def export(session: DB, user: Teacher, filters: Annotated[Filters, Depends()]):
    rows = session.execute(
        released_results(user, **filters.values)
        .order_by(Quiz.closes_at, User.last_name)
        .limit(10001)
    ).all()
    if len(rows) > 10000:
        raise HTTPException(422, "Narrow filters to export at most 10,000 rows.")
    data = [
        {
            **fields(r, *RESULT_FIELDS),
            "student": u.first_name + " " + u.last_name,
            "assessment": q.title,
            "closed_at": q.closes_at.isoformat(),
        }
        for r, a, q, u in rows
    ]
    return Response(
        csv_text(data),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="quizai-results.csv"'},
    )


@router.get("/results/summary")
def summary(session: DB, user: Authenticated, filters: Annotated[Filters, Depends()]):
    subquery = (
        released_results(user, **filters.values)
        .with_only_columns(
            Result.earned_points.label("points"), Result.max_points.label("maximum")
        )
        .subquery()
    )
    row = session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(subquery.c.points), 0),
            func.coalesce(func.sum(subquery.c.maximum), 0),
        )
    ).one()
    return {
        "assessments": row[0],
        "earned_points": str(row[1]),
        "max_points": str(row[2]),
    }


@router.get("/quizzes/{quiz_id}/monitor")
def monitor(quiz_id: UUID, session: DB, user: Teacher):
    quiz = owned_quiz(session, user.id, quiz_id)
    attempts = session.execute(
        select(Attempt, User)
        .join(User, User.id == Attempt.student_id)
        .where(Attempt.quiz_id == quiz.id)
    ).all()
    eligible = session.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(Enrollment.class_id == quiz.class_id, Enrollment.status == "approved")
    )
    return {
        "server_now": datetime.now(UTC),
        "closes_at": quiz.closes_at,
        "eligible": eligible,
        "not_started": max(0, eligible - len(attempts)),
        "attempts": [
            {
                **fields(a, "id", "status", "started_at", "submitted_at"),
                "student": u.first_name + " " + u.last_name,
            }
            for a, u in attempts
        ],
    }


@router.get("/quizzes/{quiz_id}/report")
def assessment_report(
    quiz_id: UUID, session: DB, user: Teacher, offset: int = Query(0, ge=0)
):
    quiz = owned_quiz(session, user.id, quiz_id)
    if quiz.status != "closed" or quiz.closes_at > datetime.now(UTC):
        return {"status": "locked", "release_at": quiz.closes_at}
    ranking = (
        select(
            User.id,
            User.first_name,
            User.last_name,
            Result.earned_points,
            Result.accuracy,
            func.dense_rank().over(order_by=Result.earned_points.desc()).label("rank"),
        )
        .select_from(Result)
        .join(Attempt, Result.attempt_id == Attempt.id)
        .join(User, User.id == Attempt.student_id)
        .where(
            Attempt.quiz_id == quiz.id,
            Result.released_at.is_not(None),
            Result.released_at <= datetime.now(UTC),
        )
    )
    rows = session.execute(
        ranking.order_by(Result.earned_points.desc(), User.last_name, User.id)
        .offset(offset)
        .limit(100)
    ).all()
    stats = session.execute(
        select(
            func.count(),
            func.avg(Result.accuracy),
            func.min(Result.accuracy),
            func.max(Result.accuracy),
        )
        .select_from(Result)
        .join(Attempt, Result.attempt_id == Attempt.id)
        .where(
            Attempt.quiz_id == quiz.id,
            Result.released_at.is_not(None),
            Result.released_at <= datetime.now(UTC),
        )
    ).one()
    participants = select(Attempt.student_id).where(Attempt.quiz_id == quiz.id)
    historical = select(Enrollment.student_id).where(
        Enrollment.class_id == quiz.class_id,
        Enrollment.approved_at.is_not(None),
        Enrollment.approved_at <= quiz.closes_at,
        (Enrollment.ended_at.is_(None)) | (Enrollment.ended_at >= quiz.opens_at),
    )
    eligible = historical.union(participants).subquery()
    eligible_count = session.scalar(select(func.count()).select_from(eligible))
    return {
        "status": "released",
        "eligible": eligible_count,
        "participants": stats[0],
        "absent": max(0, eligible_count - stats[0]),
        "completion_rate": round(Decimal(stats[0]) * 100 / Decimal(eligible_count), 2)
        if eligible_count
        else Decimal("0.00"),
        "average_accuracy": stats[1],
        "lowest_accuracy": stats[2],
        "highest_accuracy": stats[3],
        "rankings": [
            {
                "student_id": r.id,
                "student": r.first_name + " " + r.last_name,
                "earned_points": str(r.earned_points),
                "accuracy": str(r.accuracy),
                "rank": r.rank,
            }
            for r in rows
        ],
    }
