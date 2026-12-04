from fastapi import HTTPException
from sqlalchemy import select

from app.modules.academics.models import TeachingAssignment
from app.modules.academics.permissions import teaching
from app.modules.assessments.models import Quiz, QuizSession


def owned_quiz(db, user_id, identifier, lock=False):
    query = (
        select(Quiz)
        .join(TeachingAssignment, TeachingAssignment.id == Quiz.assignment_id)
        .where(Quiz.id == identifier, TeachingAssignment.teacher_id == user_id)
    )
    if lock:
        query = query.with_for_update(of=Quiz)
    row = db.scalar(query)
    if row is None:
        raise HTTPException(404, "Assessment not found.")
    return row


def editable(db, user_id, identifier):
    quiz = owned_quiz(db, user_id, identifier, True)
    teaching(db, user_id, quiz.assignment_id)
    if quiz.status == "archived":
        raise HTTPException(409, "Archived assessment content cannot be edited.")
    if db.scalar(select(QuizSession.id).where(QuizSession.quiz_id == quiz.id).limit(1)):
        raise HTTPException(
            409,
            "Question content and scoring rules are immutable after publication. Duplicate it to make changes.",
        )
    return quiz


def owned_session(db, user_id, identifier, lock=False):
    query = (
        select(QuizSession)
        .join(Quiz, Quiz.id == QuizSession.quiz_id)
        .join(TeachingAssignment, TeachingAssignment.id == Quiz.assignment_id)
        .where(QuizSession.id == identifier, TeachingAssignment.teacher_id == user_id)
    )
    if lock:
        query = query.with_for_update(of=QuizSession)
    row = db.scalar(query)
    if row is None:
        raise HTTPException(404, "Assessment session not found.")
    return row
