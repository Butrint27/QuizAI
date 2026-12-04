from sqlalchemy import select

from app.core.config import Settings
from app.core.time import now
from app.modules.academics.models import (
    AcademicYear,
    Classroom,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.assessments.eligibility import roster, state
from app.modules.assessments.models import Question, Quiz, QuizSession, QuizTopic
from app.modules.auth.models import User


def context(db, quiz):
    assignment = db.get(TeachingAssignment, quiz.assignment_id)
    room = db.get(Classroom, assignment.classroom_id)
    teacher = db.get(User, assignment.teacher_id)
    return {
        "classroom_id": room.id,
        "classroom_name": room.name,
        "grade_level": room.grade_level,
        "academic_year_id": assignment.academic_year_id,
        "academic_year": db.get(AcademicYear, assignment.academic_year_id).name,
        "semester_id": assignment.semester_id,
        "semester_number": db.get(Semester, assignment.semester_id).number,
        "subject_id": assignment.subject_id,
        "subject_name": db.get(Subject, assignment.subject_id).name,
        "teacher_name": teacher.first_name + " " + teacher.last_name,
        "teacher_id": teacher.id,
    }


def session_info(db, row):
    quiz = db.get(Quiz, row.quiz_id)
    return {
        "id": row.id,
        "quiz_id": row.quiz_id,
        "title": quiz.title,
        "assessment_type": quiz.assessment_type,
        "question_count": quiz.question_count,
        "max_points": str(row.max_points),
        "opens_at": row.opens_at,
        "closes_at": row.closes_at,
        "status": state(row),
        "server_now": now(),
        "source_session_id": row.source_session_id,
        "counts_for_credit": row.counts_for_credit,
        "timezone": Settings().school_timezone,
        "configured_duration_minutes": quiz.duration_minutes,
        **context(db, quiz),
    }


def quiz_info(db, row, detail=False):
    result = {
        "timezone": Settings().school_timezone,
        "server_now": now(),
        "id": row.id,
        "title": row.title,
        "description": row.description,
        "assessment_type": row.assessment_type,
        "difficulty": row.difficulty,
        "question_count": row.question_count,
        "max_points": str(row.max_points),
        "duration_minutes": row.duration_minutes,
        "grading_scale_id": row.grading_scale_id,
        "status": row.status,
        "revision": row.revision,
        **context(db, row),
    }
    sessions = db.scalars(
        select(QuizSession)
        .where(QuizSession.quiz_id == row.id)
        .order_by(QuizSession.created_at.desc())
    ).all()
    result["sessions"] = [session_info(db, s) for s in sessions]
    if detail:
        assignment = db.get(TeachingAssignment, row.assignment_id)
        result["eligible_count"] = len(db.scalars(roster(assignment)).all())
        result["scope"] = [
            {"id": s.id, "chapter_title": s.chapter_title, "topic_title": s.topic_title}
            for s in db.scalars(select(QuizTopic).where(QuizTopic.quiz_id == row.id))
        ]
        result["questions"] = [
            {
                "id": q.id,
                "scope_id": q.scope_id,
                "text": q.text,
                "options": q.options,
                "correct_option": q.correct_option,
                "explanation": q.explanation,
                "difficulty": q.difficulty,
                "approved": q.approved,
                "position": q.position,
            }
            for q in db.scalars(
                select(Question)
                .where(Question.quiz_id == row.id)
                .order_by(Question.position)
            )
        ]
        result["content_locked"] = bool(sessions)
    return result
