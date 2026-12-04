import copy
import hashlib
import json
from datetime import UTC
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.core.time import now
from app.modules.academics.models import Classroom, TeachingAssignment
from app.modules.academics.permissions import teaching
from app.modules.ai.models import GenerationJob
from app.modules.assessments.content import scale_for_teacher
from app.modules.assessments.eligibility import roster
from app.modules.assessments.models import (
    Question,
    Quiz,
    QuizSession,
    SessionParticipant,
)
from app.modules.assessments.permissions import owned_quiz
from app.modules.audit.service import audit


def publish(db, user, quiz_id, payload, source=None):
    original = owned_quiz(db, user.id, quiz_id)
    assignment = teaching(db, user.id, original.assignment_id)
    db.scalar(
        select(Classroom)
        .where(Classroom.id == assignment.classroom_id)
        .with_for_update()
    )
    quiz = owned_quiz(db, user.id, quiz_id, True)
    credit = (
        False
        if quiz.assessment_type == "practice"
        else bool(payload.counts_for_credit)
        if source
        else True
    )
    if quiz.assessment_type == "practice" and payload.counts_for_credit:
        raise HTTPException(
            422, "Practice assessments cannot count toward the academic gradebook."
        )
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "quiz": str(quiz.id),
                "source": str(source.id) if source else None,
                "mode": payload.schedule_mode,
                "opening": payload.opens_at.astimezone(UTC).isoformat()
                if payload.opens_at
                else None,
                "duration": payload.duration_minutes,
                "credit": credit,
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    existing = db.scalar(
        select(QuizSession).where(QuizSession.request_id == payload.request_id)
    )
    if existing:
        if existing.quiz_id != quiz.id or existing.request_hash != fingerprint:
            raise HTTPException(
                409, "This publication request was already used with different details."
            )
        return existing
    if source is not None and source.status not in ("closed", "archived"):
        raise HTTPException(409, "Only completed assessments can be reopened.")
    if source is None and db.scalar(
        select(QuizSession.id).where(QuizSession.quiz_id == quiz.id).limit(1)
    ):
        raise HTTPException(409, "Use Reopen assessment to create another session.")
    if db.scalar(
        select(GenerationJob.id)
        .where(
            GenerationJob.quiz_id == quiz.id,
            GenerationJob.status.in_(["queued", "loading", "generating", "validating"]),
        )
        .limit(1)
    ):
        raise HTTPException(409, "Finish or cancel generation before publishing.")
    questions = db.scalars(select(Question).where(Question.quiz_id == quiz.id)).all()
    if len(questions) != quiz.question_count or not all(q.approved for q in questions):
        raise HTTPException(
            409,
            "Review and approve exactly the requested number of questions before publishing.",
        )
    from app.modules.assessments.scheduling import resolve

    opening, closing = resolve(db, assignment, payload)
    students = db.scalars(roster(assignment)).all()
    if not students:
        raise HTTPException(
            409,
            "No approved eligible students. Review classroom enrollment before publishing.",
        )
    policy = copy.deepcopy(
        source.grading_policy
        if source
        else scale_for_teacher(db, user.id, quiz.grading_scale_id).thresholds
    )
    session = QuizSession(
        id=uuid4(),
        quiz_id=quiz.id,
        source_session_id=source.id if source else None,
        request_id=payload.request_id,
        request_hash=fingerprint,
        opens_at=opening,
        closes_at=closing,
        counts_for_credit=credit,
        grading_policy=policy,
        max_points=source.max_points if source else quiz.max_points,
        status="scheduled",
    )
    db.add(session)
    db.flush()
    for student in students:
        db.add(
            SessionParticipant(
                session_id=session.id,
                student_id=student.student_id,
                classroom_id=student.classroom_id,
                enrollment_id=student.id,
            )
        )
    quiz.status = "published"
    audit(
        db,
        user.id,
        "assessment_reopened" if source else "assessment_published",
        session.id,
        {"quiz_id": str(quiz.id), "counts_for_credit": credit},
    )
    db.flush()
    return session


def include_late_enrollment(db, enrollment):
    sessions = db.scalars(
        select(QuizSession)
        .join(Quiz, Quiz.id == QuizSession.quiz_id)
        .join(TeachingAssignment, TeachingAssignment.id == Quiz.assignment_id)
        .where(
            TeachingAssignment.classroom_id == enrollment.classroom_id,
            TeachingAssignment.academic_year_id == enrollment.academic_year_id,
            TeachingAssignment.status == "approved",
            TeachingAssignment.is_active.is_(True),
            QuizSession.status == "scheduled",
            QuizSession.closes_at > now(),
        )
        .with_for_update(of=QuizSession)
    ).all()
    for session in sessions:
        if (
            db.scalar(
                select(SessionParticipant.id).where(
                    SessionParticipant.session_id == session.id,
                    SessionParticipant.student_id == enrollment.student_id,
                )
            )
            is None
        ):
            db.add(
                SessionParticipant(
                    session_id=session.id,
                    student_id=enrollment.student_id,
                    classroom_id=enrollment.classroom_id,
                    enrollment_id=enrollment.id,
                )
            )
    db.flush()
