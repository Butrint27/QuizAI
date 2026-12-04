from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from app.modules.academics.models import TeachingAssignment
from app.modules.academics.permissions import teaching
from app.modules.assessments.models import Question, Quiz, QuizTopic
from app.modules.assessments.permissions import editable
from app.modules.audit.service import audit
from app.modules.curriculum.models import Chapter, LearningTopic
from app.modules.grading.models import GradingScale


def scale_for_teacher(db, user_id, identifier):
    row = db.get(GradingScale, identifier)
    if row is None or not row.is_active or row.teacher_id not in (None, user_id):
        raise HTTPException(422, "Choose an authorized active grading scale.")
    return row


def resolve_assignment(db, user_id, classroom_id, subject_id, semester_id):
    row = db.scalar(
        select(TeachingAssignment).where(
            TeachingAssignment.teacher_id == user_id,
            TeachingAssignment.classroom_id == classroom_id,
            TeachingAssignment.subject_id == subject_id,
            TeachingAssignment.semester_id == semester_id,
            TeachingAssignment.status == "approved",
            TeachingAssignment.is_active.is_(True),
        )
    )
    if row is None:
        raise HTTPException(
            404, "You are not authorized for this classroom, subject and semester."
        )
    return teaching(db, user_id, row.id)


def create_quiz(db, user, payload):
    assignment = resolve_assignment(
        db, user.id, payload.classroom_id, payload.subject_id, payload.semester_id
    )
    scale_for_teacher(db, user.id, payload.grading_scale_id)
    chapters = db.scalars(
        select(Chapter).where(
            Chapter.assignment_id == assignment.id, Chapter.is_active.is_(True)
        )
    ).all()
    topics = db.scalars(
        select(LearningTopic).where(
            LearningTopic.chapter_id.in_([c.id for c in chapters]),
            LearningTopic.is_active.is_(True),
        )
    ).all()
    if not set(payload.chapter_ids) <= {c.id for c in chapters} or not set(
        payload.topic_ids
    ) <= {t.id for t in topics}:
        raise HTTPException(
            422, "Select curriculum belonging to your authorized subject."
        )
    selected = set(payload.chapter_ids) | {
        t.chapter_id for t in topics if t.id in payload.topic_ids
    }
    scope = []
    for chapter in chapters:
        if chapter.id not in selected:
            continue
        chosen = [
            t
            for t in topics
            if t.chapter_id == chapter.id and t.id in payload.topic_ids
        ]
        if chosen:
            if not chapter.covered and any(not t.covered for t in chosen):
                raise HTTPException(422, "Only covered curriculum may be selected.")
            scope.extend((chapter, t) for t in chosen)
        elif chapter.covered:
            scope.append((chapter, None))
        else:
            raise HTTPException(
                422, "Select covered topics or mark the chapter covered."
            )
    if not scope:
        raise HTTPException(422, "Select covered curriculum.")
    quiz = Quiz(
        id=uuid4(),
        assignment_id=assignment.id,
        **payload.model_dump(
            exclude={
                "classroom_id",
                "subject_id",
                "semester_id",
                "chapter_ids",
                "topic_ids",
            }
        ),
    )
    db.add(quiz)
    db.flush()
    for chapter, topic in scope:
        db.add(
            QuizTopic(
                quiz_id=quiz.id,
                chapter_id=chapter.id,
                topic_id=topic.id if topic else None,
                chapter_title=chapter.title,
                topic_title=topic.title if topic else None,
            )
        )
    audit(db, user.id, "assessment_created", quiz.id)
    db.flush()
    return quiz


def save_question(db, user, quiz_id, payload, identifier=None):
    quiz = editable(db, user.id, quiz_id)
    if (
        db.scalar(
            select(QuizTopic.id).where(
                QuizTopic.id == payload.scope_id, QuizTopic.quiz_id == quiz.id
            )
        )
        is None
    ):
        raise HTTPException(422, "Choose this assessment’s selected curriculum.")
    duplicate = select(Question.id).where(
        Question.quiz_id == quiz.id,
        func.lower(func.trim(Question.text)) == payload.text.strip().lower(),
    )
    if identifier:
        duplicate = duplicate.where(Question.id != identifier)
    if db.scalar(duplicate):
        raise HTTPException(409, "This assessment already contains that question.")
    if identifier:
        row = db.scalar(
            select(Question).where(
                Question.id == identifier, Question.quiz_id == quiz.id
            )
        )
        if row is None:
            raise HTTPException(404, "Question not found.")
        for key, value in payload.model_dump().items():
            setattr(row, key, value)
    else:
        count = db.scalar(
            select(func.count())
            .select_from(Question)
            .where(Question.quiz_id == quiz.id)
        )
        if count >= 30:
            raise HTTPException(409, "An assessment supports at most 30 questions.")
        row = Question(
            quiz_id=quiz.id,
            position=(
                db.scalar(
                    select(func.max(Question.position)).where(
                        Question.quiz_id == quiz.id
                    )
                )
                or 0
            )
            + 1,
            **payload.model_dump(),
        )
        db.add(row)
    quiz.revision += 1
    db.flush()
    audit(db, user.id, "question_saved", row.id)
    return row
