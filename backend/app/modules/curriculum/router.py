from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.api.dependencies import DB, Teacher
from app.modules.academics.models import TeachingAssignment
from app.modules.academics.permissions import teaching
from app.modules.academics.queries import assignment_output, record
from app.modules.audit.service import audit
from app.modules.curriculum.models import Chapter, LearningTopic

router = APIRouter(prefix="/api/v1/curriculum", tags=["Curriculum"])


class CurriculumInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=255)
    covered: bool = Field(default=False, strict=True)


@router.get("/{assignment_id}")
def curriculum(assignment_id: UUID, db: DB, user: Teacher):
    assignment = teaching(db, user.id, assignment_id, False)
    if assignment.status != "approved":
        raise HTTPException(403, "Teaching approval is required first.")
    chapters = db.scalars(
        select(Chapter)
        .where(Chapter.assignment_id == assignment.id)
        .order_by(Chapter.position)
    ).all()
    topics = db.scalars(
        select(LearningTopic)
        .where(LearningTopic.chapter_id.in_([c.id for c in chapters]))
        .order_by(LearningTopic.position)
    ).all()
    return {
        "assignment": assignment_output(db, assignment),
        "chapters": [
            {**record(c), "topics": [record(t) for t in topics if t.chapter_id == c.id]}
            for c in chapters
        ],
    }


@router.post("/{assignment_id}/chapters", status_code=201)
def chapter_create(
    assignment_id: UUID, payload: CurriculumInput, db: DB, user: Teacher
):
    teaching(db, user.id, assignment_id)
    db.scalar(
        select(TeachingAssignment)
        .where(TeachingAssignment.id == assignment_id)
        .with_for_update()
    )
    position = (
        db.scalar(
            select(func.max(Chapter.position)).where(
                Chapter.assignment_id == assignment_id
            )
        )
        or 0
    ) + 1
    row = Chapter(
        assignment_id=assignment_id, position=position, **payload.model_dump()
    )
    db.add(row)
    db.flush()
    audit(db, user.id, "chapter_created", row.id)
    return record(row)


def chapter_owned(db, user, identifier):
    row = db.get(Chapter, identifier)
    if row is None:
        raise HTTPException(404, "Chapter not found.")
    teaching(db, user.id, row.assignment_id)
    return row


@router.put("/chapters/{identifier}")
def chapter_edit(identifier: UUID, payload: CurriculumInput, db: DB, user: Teacher):
    row = chapter_owned(db, user, identifier)
    row.title = payload.title
    row.covered = payload.covered
    db.flush()
    audit(db, user.id, "chapter_updated", row.id)
    return record(row)


@router.post("/chapters/{identifier}/topics", status_code=201)
def topic_create(identifier: UUID, payload: CurriculumInput, db: DB, user: Teacher):
    chapter = chapter_owned(db, user, identifier)
    if not chapter.is_active:
        raise HTTPException(409, "Restore the chapter before adding a topic.")
    db.scalar(select(Chapter).where(Chapter.id == identifier).with_for_update())
    position = (
        db.scalar(
            select(func.max(LearningTopic.position)).where(
                LearningTopic.chapter_id == identifier
            )
        )
        or 0
    ) + 1
    row = LearningTopic(
        chapter_id=chapter.id, position=position, **payload.model_dump()
    )
    db.add(row)
    db.flush()
    audit(db, user.id, "topic_created", row.id)
    return record(row)


@router.put("/topics/{identifier}")
def topic_edit(identifier: UUID, payload: CurriculumInput, db: DB, user: Teacher):
    row = db.get(LearningTopic, identifier)
    if row is None:
        raise HTTPException(404, "Learning topic not found.")
    chapter_owned(db, user, row.chapter_id)
    row.title = payload.title
    row.covered = payload.covered
    db.flush()
    audit(db, user.id, "topic_updated", row.id)
    return record(row)


@router.post("/{kind}/{identifier}/{action}")
def archive_or_restore(kind: str, identifier: UUID, action: str, db: DB, user: Teacher):
    if kind not in ("chapters", "topics") or action not in ("archive", "restore"):
        raise HTTPException(404, "Curriculum operation not found.")
    if kind == "chapters":
        row = chapter_owned(db, user, identifier)
    else:
        row = db.get(LearningTopic, identifier)
        if row is None:
            raise HTTPException(404, "Topic not found.")
        parent = chapter_owned(db, user, row.chapter_id)
        if action == "restore" and not parent.is_active:
            raise HTTPException(409, "Restore the chapter first.")
    row.is_active = action == "restore"
    db.flush()
    audit(db, user.id, "curriculum_" + action, row.id)
    return record(row)
