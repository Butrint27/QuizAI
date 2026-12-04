from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import delete, select

from app.api.dependencies import DB, Teacher
from app.core.time import now
from app.modules.academics.models import TeachingAssignment
from app.modules.academics.permissions import teaching
from app.modules.ai.models import GenerationJob
from app.modules.assessments.content import (
    create_quiz,
    resolve_assignment,
    save_question,
    scale_for_teacher,
)
from app.modules.assessments.eligibility import roster
from app.modules.assessments.models import Question, Quiz, QuizSession, QuizTopic
from app.modules.assessments.permissions import editable, owned_quiz, owned_session
from app.modules.assessments.publishing import publish
from app.modules.assessments.queries import quiz_info, session_info
from app.modules.assessments.schemas import (
    Extend,
    Publish,
    QuestionInput,
    QuizEdit,
    QuizInput,
    Reopen,
    Reorder,
)
from app.modules.audit.service import audit

router = APIRouter(prefix="/api/v1", tags=["Teacher assessments"])


@router.get("/quizzes")
def quizzes(db: DB, user: Teacher, offset: int = Query(0, ge=0)):
    rows = db.scalars(
        select(Quiz)
        .join(TeachingAssignment, TeachingAssignment.id == Quiz.assignment_id)
        .where(TeachingAssignment.teacher_id == user.id)
        .order_by(Quiz.created_at.desc())
        .offset(offset)
        .limit(50)
    ).all()
    return [quiz_info(db, q) for q in rows]


@router.get("/quizzes/eligibility")
def eligibility(
    classroom_id: UUID, subject_id: UUID, semester_id: UUID, db: DB, user: Teacher
):
    assignment = resolve_assignment(db, user.id, classroom_id, subject_id, semester_id)
    return {"eligible_count": len(db.scalars(roster(assignment)).all())}


@router.post("/quizzes", status_code=201)
def create(payload: QuizInput, db: DB, user: Teacher):
    return quiz_info(db, create_quiz(db, user, payload), True)


@router.get("/quizzes/{identifier}")
def detail(identifier: UUID, db: DB, user: Teacher):
    return quiz_info(db, owned_quiz(db, user.id, identifier), True)


@router.put("/quizzes/{identifier}")
def edit(identifier: UUID, payload: QuizEdit, db: DB, user: Teacher):
    row = editable(db, user.id, identifier)
    scale_for_teacher(db, user.id, payload.grading_scale_id)
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    row.revision += 1
    db.flush()
    return quiz_info(db, row, True)


@router.post("/quizzes/{identifier}/questions", status_code=201)
def question_create(identifier: UUID, payload: QuestionInput, db: DB, user: Teacher):
    row = save_question(db, user, identifier, payload)
    return {"id": row.id}


@router.put("/quizzes/{identifier}/questions/{question_id}")
def question_edit(
    identifier: UUID, question_id: UUID, payload: QuestionInput, db: DB, user: Teacher
):
    row = save_question(db, user, identifier, payload, question_id)
    return {"id": row.id}


@router.delete("/quizzes/{identifier}/questions/{question_id}", status_code=204)
def question_delete(identifier: UUID, question_id: UUID, db: DB, user: Teacher):
    quiz = editable(db, user.id, identifier)
    row = db.scalar(
        select(Question).where(Question.id == question_id, Question.quiz_id == quiz.id)
    )
    if row is None:
        raise HTTPException(404, "Question not found.")
    for job in db.scalars(
        select(GenerationJob).where(GenerationJob.question_id == row.id)
    ):
        job.question_id = None
        if job.status not in ("completed", "cancelled"):
            job.status = "cancelled"
    db.flush()
    db.delete(row)
    quiz.revision += 1
    db.flush()


@router.put("/quizzes/{identifier}/order")
def reorder(identifier: UUID, payload: Reorder, db: DB, user: Teacher):
    quiz = editable(db, user.id, identifier)
    questions = db.scalars(select(Question).where(Question.quiz_id == quiz.id)).all()
    if set(payload.question_ids) != {q.id for q in questions} or len(
        payload.question_ids
    ) != len(questions):
        raise HTTPException(422, "Provide every question exactly once.")
    for index, q in enumerate(questions):
        q.position = 1000 + index
    db.flush()
    lookup = {q.id: q for q in questions}
    for index, question_identifier in enumerate(payload.question_ids):
        lookup[question_identifier].position = index
    quiz.revision += 1
    db.flush()
    return {"status": "reordered"}


@router.post("/quizzes/{identifier}/approve")
def approve(identifier: UUID, db: DB, user: Teacher):
    quiz = editable(db, user.id, identifier)
    questions = db.scalars(select(Question).where(Question.quiz_id == quiz.id)).all()
    if len(questions) != quiz.question_count:
        raise HTTPException(
            409, "Create the configured number of questions before approving."
        )
    for q in questions:
        q.approved = True
    quiz.revision += 1
    quiz.status = "review"
    db.flush()
    return {"status": "approved"}


@router.post("/quizzes/{identifier}/publish", status_code=201)
def publication(identifier: UUID, payload: Publish, db: DB, user: Teacher):
    return session_info(db, publish(db, user, identifier, payload))


@router.get("/sessions/{identifier}")
def session_detail(identifier: UUID, db: DB, user: Teacher):
    return session_info(db, owned_session(db, user.id, identifier))


@router.post("/sessions/{identifier}/reopen", status_code=201)
def reopen(identifier: UUID, payload: Reopen, db: DB, user: Teacher):
    source = owned_session(db, user.id, identifier)
    return session_info(db, publish(db, user, source.quiz_id, payload, source))


@router.post("/quizzes/{identifier}/duplicate", status_code=201)
def duplicate(identifier: UUID, db: DB, user: Teacher):
    source = owned_quiz(db, user.id, identifier, True)
    teaching(db, user.id, source.assignment_id)
    copy = Quiz(
        id=uuid4(),
        title=source.title[:240] + " (copy)",
        status="draft",
        **{
            key: getattr(source, key)
            for key in (
                "assignment_id",
                "grading_scale_id",
                "description",
                "assessment_type",
                "difficulty",
                "question_count",
                "max_points",
                "duration_minutes",
            )
        },
    )
    db.add(copy)
    db.flush()
    scopes = {}
    for old in db.scalars(select(QuizTopic).where(QuizTopic.quiz_id == source.id)):
        scope = QuizTopic(
            id=uuid4(),
            quiz_id=copy.id,
            **{
                key: getattr(old, key)
                for key in ("chapter_id", "topic_id", "chapter_title", "topic_title")
            },
        )
        db.add(scope)
        scopes[old.id] = scope.id
    db.flush()
    for old in db.scalars(select(Question).where(Question.quiz_id == source.id)):
        db.add(
            Question(
                quiz_id=copy.id,
                scope_id=scopes[old.scope_id],
                approved=False,
                **{
                    key: getattr(old, key)
                    for key in (
                        "text",
                        "options",
                        "correct_option",
                        "explanation",
                        "difficulty",
                        "position",
                    )
                },
            )
        )
    db.flush()
    audit(
        db,
        user.id,
        "assessment_duplicated",
        copy.id,
        {"source_quiz_id": str(source.id)},
    )
    return quiz_info(db, copy, True)


@router.delete("/quizzes/{identifier}", status_code=204)
def delete_draft(identifier: UUID, db: DB, user: Teacher):
    quiz = owned_quiz(db, user.id, identifier, True)
    if db.scalar(select(QuizSession.id).where(QuizSession.quiz_id == quiz.id).limit(1)):
        raise HTTPException(
            409, "Published assessments must be archived rather than deleted."
        )
    db.execute(delete(GenerationJob).where(GenerationJob.quiz_id == quiz.id))
    db.execute(delete(Question).where(Question.quiz_id == quiz.id))
    db.execute(delete(QuizTopic).where(QuizTopic.quiz_id == quiz.id))
    db.delete(quiz)
    audit(db, user.id, "draft_deleted", identifier)


@router.post("/quizzes/{identifier}/archive")
def archive(identifier: UUID, db: DB, user: Teacher):
    quiz = owned_quiz(db, user.id, identifier, True)
    if db.scalar(
        select(QuizSession.id)
        .where(
            QuizSession.quiz_id == quiz.id,
            QuizSession.status == "scheduled",
            QuizSession.closes_at > now(),
        )
        .limit(1)
    ):
        raise HTTPException(
            409, "Close or cancel scheduled/active sessions before archiving."
        )
    quiz.status = "archived"
    audit(db, user.id, "assessment_archived", quiz.id)
    return {"status": "archived"}


@router.get("/sessions/{identifier}/monitor")
def participation(identifier: UUID, db: DB, user: Teacher):
    from app.modules.assessments.monitoring import monitor

    return monitor(db, owned_session(db, user.id, identifier))


@router.post("/sessions/{identifier}/extend")
def extend(identifier: UUID, payload: Extend, db: DB, user: Teacher):
    from datetime import timedelta

    from app.modules.attempts.models import Attempt

    session = owned_session(db, user.id, identifier, True)
    if session.status != "scheduled" or session.closes_at <= now():
        raise HTTPException(
            409, "Only a scheduled or active assessment may be extended."
        )
    from app.core.time import school_zone
    from app.modules.academics.models import Semester, TeachingAssignment

    quiz = db.get(Quiz, session.quiz_id)
    assignment = db.get(TeachingAssignment, quiz.assignment_id)
    closing = session.closes_at + timedelta(minutes=payload.additional_minutes)
    if (
        closing - session.opens_at > timedelta(minutes=1440)
        or closing.astimezone(school_zone()).date()
        > db.get(Semester, assignment.semester_id).ends_on
    ):
        raise HTTPException(
            422,
            "The extended window must be at most 24 hours and remain inside the semester.",
        )
    session.closes_at = closing
    for attempt in db.scalars(
        select(Attempt)
        .where(Attempt.session_id == session.id, Attempt.status == "in_progress")
        .with_for_update()
    ):
        attempt.deadline_at = session.closes_at
    audit(
        db,
        user.id,
        "deadline_extended",
        session.id,
        {"additional_minutes": payload.additional_minutes},
    )
    db.flush()
    return session_info(db, session)


@router.post("/sessions/{identifier}/close")
def close_early(identifier: UUID, db: DB, user: Teacher):
    from app.background.deadlines import finalize_session
    from app.modules.attempts.models import Attempt

    session = owned_session(db, user.id, identifier, True)
    if session.status != "scheduled":
        return session_info(db, session)
    if now() <= session.opens_at:
        raise HTTPException(409, "Cancel an unopened session instead of closing it.")
    session.closes_at = min(now(), session.closes_at)
    for attempt in db.scalars(
        select(Attempt)
        .where(Attempt.session_id == session.id, Attempt.status == "in_progress")
        .with_for_update()
    ):
        attempt.deadline_at = session.closes_at
    finalize_session(db, session)
    audit(db, user.id, "assessment_closed_early", session.id)
    return session_info(db, session)


@router.post("/sessions/{identifier}/cancel")
def cancel_scheduled(identifier: UUID, db: DB, user: Teacher):
    from app.modules.attempts.models import Attempt

    session = owned_session(db, user.id, identifier, True)
    if session.status != "scheduled" or db.scalar(
        select(Attempt.id).where(Attempt.session_id == session.id).limit(1)
    ):
        raise HTTPException(
            409,
            "Only sessions without participation can be cancelled. Close active work instead.",
        )
    session.status = "cancelled"
    audit(db, user.id, "session_cancelled", session.id)
    return session_info(db, session)


@router.put("/sessions/{identifier}/schedule")
def reschedule(identifier: UUID, payload: Publish, db: DB, user: Teacher):
    from app.modules.attempts.models import Attempt

    session = owned_session(db, user.id, identifier, True)
    if (
        session.status != "scheduled"
        or now() >= session.opens_at
        or db.scalar(
            select(Attempt.id).where(Attempt.session_id == session.id).limit(1)
        )
    ):
        raise HTTPException(
            409, "Only unopened sessions without participation may be rescheduled."
        )
    from app.modules.assessments.scheduling import resolve

    quiz = db.get(Quiz, session.quiz_id)
    assignment = teaching(db, user.id, quiz.assignment_id)
    opening, closing = resolve(db, assignment, payload)
    session.opens_at = opening
    session.closes_at = closing
    audit(db, user.id, "session_rescheduled", session.id)
    db.flush()
    return session_info(db, session)
