from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.modules.academics.service import require_assignment
from app.modules.audit.models import AuditLog
from app.modules.curriculum.models import Chapter, CurriculumProgress
from app.modules.quizzes.models import Question, Quiz, QuizTopic

EDITABLE = {"draft", "under_review"}


def owned_quiz(session, user_id, quiz_id, editable=False):
    quiz = session.scalar(
        select(Quiz)
        .where(Quiz.id == quiz_id, Quiz.teacher_id == user_id)
        .with_for_update()
    )
    if quiz is None:
        raise HTTPException(404, "Assessment not found.")
    if editable and (quiz.published_at is not None or quiz.status not in EDITABLE):
        raise HTTPException(
            409, "This assessment cannot be edited in its current state."
        )
    return quiz


def create_quiz(session, user_id, payload):
    assignment = require_assignment(session, user_id, payload.assignment_id)
    chapters = session.scalars(
        select(Chapter)
        .where(
            Chapter.id.in_(payload.chapter_ids),
            Chapter.subject_id == assignment.subject_id,
            Chapter.is_active.is_(True),
        )
        .options(selectinload(Chapter.topics))
    ).all()
    if len(chapters) != len(set(payload.chapter_ids)):
        raise HTTPException(422, "Selected chapters do not belong to this subject.")
    known_topics = {topic.id for chapter in chapters for topic in chapter.topics}
    if not set(payload.topic_ids).issubset(known_topics):
        raise HTTPException(
            422, "Selected topics do not belong to the chosen chapters."
        )
    progress = session.scalars(
        select(CurriculumProgress).where(
            CurriculumProgress.class_id == assignment.class_id,
            CurriculumProgress.subject_id == assignment.subject_id,
            CurriculumProgress.is_completed.is_(True),
        )
    ).all()
    completed_chapters = {item.chapter_id for item in progress if item.topic_id is None}
    completed_topics = {item.topic_id for item in progress if item.topic_id is not None}
    scope = []
    for chapter in chapters:
        selected = [t for t in chapter.topics if t.id in payload.topic_ids]
        if selected:
            for topic in selected:
                if (
                    chapter.id not in completed_chapters
                    and topic.id not in completed_topics
                ):
                    raise HTTPException(
                        422, "Only completed curriculum may be selected."
                    )
                scope.append((chapter, topic))
        else:
            if chapter.id not in completed_chapters:
                raise HTTPException(
                    422, "Mark the chapter completed or select completed topics."
                )
            scope.append((chapter, None))
    quiz = Quiz(
        id=uuid4(),
        assignment_id=assignment.id,
        teacher_id=user_id,
        class_id=assignment.class_id,
        subject_id=assignment.subject_id,
        academic_year_id=assignment.academic_year_id,
        semester_id=assignment.semester_id,
        **payload.model_dump(exclude={"assignment_id", "chapter_ids", "topic_ids"}),
    )
    session.add(quiz)
    session.flush()
    for chapter, topic in scope:
        session.add(
            QuizTopic(
                quiz_id=quiz.id,
                subject_id=assignment.subject_id,
                chapter_id=chapter.id,
                topic_id=topic.id if topic else None,
                chapter_title=chapter.title,
                topic_title=topic.title if topic else None,
            )
        )
    session.flush()
    return quiz


def publish(session, user_id, quiz_id, payload):
    quiz = owned_quiz(session, user_id, quiz_id, editable=True)
    questions = session.scalars(
        select(Question)
        .where(Question.quiz_id == quiz.id)
        .options(selectinload(Question.options))
    ).all()
    if len(questions) != quiz.question_count or any(
        not q.is_approved
        or len(q.options) != 4
        or sum(o.is_correct for o in q.options) != 1
        for q in questions
    ):
        raise HTTPException(
            409,
            "Approve the requested number of questions, each with four options and one correct answer.",
        )
    now = datetime.now(UTC)
    opening = now if payload.schedule_mode == "immediate" else payload.opens_at
    if payload.schedule_mode != "immediate" and opening <= now:
        raise HTTPException(422, "Schedule opening in the future.")
    quiz.opens_at = opening
    quiz.closes_at = (
        opening + timedelta(minutes=payload.duration_minutes)
        if payload.duration_minutes is not None
        else payload.closes_at
    )
    quiz.published_at = now
    quiz.status = "scheduled"
    session.add(
        AuditLog(
            actor_id=user_id,
            action="quiz_published",
            resource_type="quiz",
            resource_id=quiz.id,
            details={},
        )
    )
    session.flush()
    return quiz
