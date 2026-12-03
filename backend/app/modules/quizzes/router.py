from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from app.modules.academics.router import DB, Teacher, fields
from app.modules.quizzes.models import Question, QuestionOption, Quiz, QuizTopic
from app.modules.quizzes.schemas import QuestionInput, QuizInput, ScheduleInput
from app.modules.quizzes.service import create_quiz, owned_quiz, publish

router = APIRouter(prefix="/api/v1/quizzes", tags=["Teacher assessments"])
QUIZ_FIELDS = (
    "id",
    "title",
    "class_id",
    "subject_id",
    "status",
    "question_count",
    "max_points",
    "opens_at",
    "closes_at",
    "published_at",
    "difficulty",
    "language",
    "draft_revision",
)


@router.get("")
def list_quizzes(session: DB, user: Teacher, offset: int = 0):
    if offset < 0:
        raise HTTPException(422, "Offset must be nonnegative.")
    return [
        fields(q, *QUIZ_FIELDS)
        for q in session.scalars(
            select(Quiz)
            .where(Quiz.teacher_id == user.id)
            .order_by(Quiz.created_at.desc())
            .offset(offset)
            .limit(100)
        )
    ]


@router.post("", status_code=201)
def create(payload: QuizInput, session: DB, user: Teacher):
    return fields(create_quiz(session, user.id, payload), *QUIZ_FIELDS)


@router.get("/{quiz_id}")
def detail(quiz_id: UUID, session: DB, user: Teacher):
    quiz = owned_quiz(session, user.id, quiz_id)
    questions = session.scalars(
        select(Question)
        .where(Question.quiz_id == quiz.id)
        .options(selectinload(Question.options))
        .order_by(Question.position)
    )
    return {
        **fields(quiz, *QUIZ_FIELDS),
        "scope": [
            fields(scope, "chapter_id", "topic_id", "chapter_title", "topic_title")
            for scope in session.scalars(
                select(QuizTopic).where(QuizTopic.quiz_id == quiz.id)
            )
        ],
        "questions": [
            {
                **fields(
                    q,
                    "id",
                    "text",
                    "explanation",
                    "difficulty",
                    "position",
                    "is_approved",
                    "chapter_id",
                    "topic_id",
                    "chapter_title",
                    "topic_title",
                ),
                "options": [
                    fields(o, "id", "text", "position", "is_correct") for o in q.options
                ],
            }
            for q in questions
        ],
    }


@router.put("/{quiz_id}/questions/{question_id}")
def edit_question(
    quiz_id: UUID, question_id: UUID, payload: QuestionInput, session: DB, user: Teacher
):
    quiz = owned_quiz(session, user.id, quiz_id, editable=True)
    question = session.scalar(
        select(Question).where(Question.id == question_id, Question.quiz_id == quiz.id)
    )
    if question is None:
        raise HTTPException(404, "Question not found.")
    if payload.chapter_id is not None:
        scope = session.scalar(
            select(QuizTopic).where(
                QuizTopic.quiz_id == quiz.id,
                QuizTopic.chapter_id == payload.chapter_id,
                QuizTopic.topic_id == payload.topic_id,
            )
        )
        if scope is None:
            raise HTTPException(
                422, "Select a chapter/topic from this assessment curriculum snapshot."
            )
        question.chapter_id = scope.chapter_id
        question.topic_id = scope.topic_id
        question.chapter_title = scope.chapter_title
        question.topic_title = scope.topic_title
    for key, value in payload.model_dump(
        exclude={"options", "correct_answer_index", "chapter_id", "topic_id"}
    ).items():
        setattr(question, key, value)
    session.execute(
        delete(QuestionOption).where(QuestionOption.question_id == question.id)
    )
    session.flush()
    for index, option in enumerate(payload.options):
        session.add(
            QuestionOption(
                question_id=question.id,
                text=option,
                position=index,
                is_correct=index == payload.correct_answer_index,
            )
        )
    quiz.draft_revision += 1
    session.flush()
    return {"id": question.id}


@router.delete("/{quiz_id}/questions/{question_id}", status_code=204)
def remove_question(quiz_id: UUID, question_id: UUID, session: DB, user: Teacher):
    quiz = owned_quiz(session, user.id, quiz_id, editable=True)
    question = session.scalar(
        select(Question).where(Question.id == question_id, Question.quiz_id == quiz.id)
    )
    if question is None:
        raise HTTPException(404, "Question not found.")
    session.execute(
        delete(QuestionOption).where(QuestionOption.question_id == question.id)
    )
    session.delete(question)
    quiz.draft_revision += 1
    session.flush()


class ReorderInput(BaseModel):
    question_ids: list[UUID] = Field(max_length=30)


@router.put("/{quiz_id}/order")
def reorder(quiz_id: UUID, payload: ReorderInput, session: DB, user: Teacher):
    quiz = owned_quiz(session, user.id, quiz_id, editable=True)
    questions = session.scalars(
        select(Question).where(Question.quiz_id == quiz.id)
    ).all()
    if set(payload.question_ids) != {q.id for q in questions} or len(
        payload.question_ids
    ) != len(questions):
        raise HTTPException(422, "Provide every question exactly once.")
    for index, q in enumerate(questions):
        q.position = 1000 + index
    session.flush()
    by_id = {q.id: q for q in questions}
    for index, question_id in enumerate(payload.question_ids):
        by_id[question_id].position = index
    quiz.draft_revision += 1
    session.flush()
    return {"status": "reordered"}


@router.post("/{quiz_id}/publish")
def schedule(quiz_id: UUID, payload: ScheduleInput, session: DB, user: Teacher):
    return fields(publish(session, user.id, quiz_id, payload), *QUIZ_FIELDS)


class CancelInput(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


@router.post("/{quiz_id}/cancel")
def cancel(quiz_id: UUID, payload: CancelInput, session: DB, user: Teacher):
    from datetime import UTC, datetime

    from app.modules.audit.models import AuditLog

    quiz = owned_quiz(session, user.id, quiz_id)
    if quiz.status in ("closed", "finalizing", "cancelled"):
        raise HTTPException(409, "The assessment cannot be cancelled in this state.")
    quiz.status = "cancelled"
    quiz.cancelled_at = datetime.now(UTC)
    quiz.cancellation_reason = payload.reason
    session.add(
        AuditLog(
            actor_id=user.id,
            action="quiz_cancelled",
            resource_type="quiz",
            resource_id=quiz.id,
            details={"reason": payload.reason},
        )
    )
    session.flush()
    return {"status": "cancelled"}
