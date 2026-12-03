from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.modules.academics.models import TeachingAssignment
from app.modules.academics.router import DB, Teacher, fields
from app.modules.curriculum.models import Chapter, CurriculumProgress, LearningTopic
from app.modules.curriculum.schemas import ChapterInput, ProgressInput, TopicInput
from app.modules.curriculum.service import require_chapter, require_subject

router = APIRouter(prefix="/api/v1/curriculum", tags=["Curriculum"])


@router.get("")
def list_curriculum(subject_id: UUID, class_id: UUID, session: DB, user: Teacher):
    allowed = session.scalar(
        select(TeachingAssignment.id).where(
            TeachingAssignment.teacher_id == user.id,
            TeachingAssignment.class_id == class_id,
            TeachingAssignment.subject_id == subject_id,
            TeachingAssignment.is_active.is_(True),
        )
    )
    if allowed is None:
        raise HTTPException(404, "Teaching context not found.")
    chapters = session.scalars(
        select(Chapter)
        .where(Chapter.subject_id == subject_id, Chapter.is_active.is_(True))
        .options(selectinload(Chapter.topics))
        .order_by(Chapter.position)
    )
    progress = session.scalars(
        select(CurriculumProgress).where(
            CurriculumProgress.class_id == class_id,
            CurriculumProgress.subject_id == subject_id,
        )
    )
    return {
        "chapters": [
            {
                **fields(c, "id", "title", "description", "position"),
                "topics": [
                    fields(t, "id", "title", "description", "position")
                    for t in c.topics
                ],
            }
            for c in chapters
        ],
        "progress": [
            fields(p, "chapter_id", "topic_id", "is_completed", "completed_at")
            for p in progress
        ],
    }


def persist(session, record):
    try:
        with session.begin_nested():
            session.add(record)
            session.flush()
    except IntegrityError:
        raise HTTPException(
            409, "That position is already occupied or the relationship is invalid."
        ) from None
    return fields(record, "id")


@router.post("/chapters", status_code=201)
def add_chapter(payload: ChapterInput, session: DB, user: Teacher):
    require_subject(session, user.id, payload.subject_id)
    return persist(session, Chapter(**payload.model_dump()))


@router.put("/chapters/{chapter_id}")
def edit_chapter(chapter_id: UUID, payload: ChapterInput, session: DB, user: Teacher):
    chapter = require_chapter(session, user.id, chapter_id)
    if chapter.subject_id != payload.subject_id:
        raise HTTPException(422, "A chapter cannot move to another subject.")
    for key, value in payload.model_dump().items():
        setattr(chapter, key, value)
    session.flush()
    return fields(chapter, "id")


@router.post("/chapters/{chapter_id}/topics", status_code=201)
def add_topic(chapter_id: UUID, payload: TopicInput, session: DB, user: Teacher):
    require_chapter(session, user.id, chapter_id)
    return persist(
        session, LearningTopic(chapter_id=chapter_id, **payload.model_dump())
    )


@router.put("/topics/{topic_id}")
def edit_topic(topic_id: UUID, payload: TopicInput, session: DB, user: Teacher):
    topic = session.get(LearningTopic, topic_id)
    if topic is None:
        raise HTTPException(404, "Topic not found.")
    require_chapter(session, user.id, topic.chapter_id)
    for key, value in payload.model_dump().items():
        setattr(topic, key, value)
    session.flush()
    return fields(topic, "id")


@router.put("/progress")
def set_progress(payload: ProgressInput, session: DB, user: Teacher):
    chapter = require_chapter(session, user.id, payload.chapter_id)
    # Serialize per assignment/class, including first-time completion inserts.
    assignment = session.scalar(
        select(TeachingAssignment)
        .where(
            TeachingAssignment.teacher_id == user.id,
            TeachingAssignment.class_id == payload.class_id,
            TeachingAssignment.subject_id == chapter.subject_id,
            TeachingAssignment.is_active.is_(True),
        )
        .with_for_update()
    )
    if assignment is None:
        raise HTTPException(404, "Teaching context not found.")
    if payload.topic_id:
        topic = session.get(LearningTopic, payload.topic_id)
        if topic is None or topic.chapter_id != chapter.id:
            raise HTTPException(422, "Topic does not belong to the chapter.")
    match = (
        CurriculumProgress.topic_id == payload.topic_id
        if payload.topic_id
        else CurriculumProgress.topic_id.is_(None)
    )
    record = session.scalar(
        select(CurriculumProgress)
        .where(
            CurriculumProgress.class_id == payload.class_id,
            CurriculumProgress.chapter_id == chapter.id,
            match,
        )
        .with_for_update()
    )
    if record is None:
        record = CurriculumProgress(
            class_id=payload.class_id,
            subject_id=chapter.subject_id,
            chapter_id=chapter.id,
            topic_id=payload.topic_id,
        )
        session.add(record)
    record.teacher_id = user.id
    record.is_completed = payload.is_completed
    record.completed_at = datetime.now(UTC) if payload.is_completed else None
    session.flush()
    return fields(record, "id", "is_completed")
