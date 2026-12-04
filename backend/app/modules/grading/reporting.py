"""Authorized gradebook ledger; only sessions taught by the requesting teacher."""

import csv
import io
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select

from app.modules.academics.models import TeachingAssignment
from app.modules.assessments.models import Quiz, QuizSession, SessionParticipant
from app.modules.assessments.queries import session_info
from app.modules.attempts.models import Attempt
from app.modules.auth.models import User
from app.modules.grading.effective import effective_grade
from app.modules.grading.models import GradeCorrection
from app.modules.grading.service import DEFAULT_SCALE, classify


def ledger(db, user, filters):
    query = (
        select(SessionParticipant, QuizSession, Quiz, TeachingAssignment, User)
        .join(QuizSession, QuizSession.id == SessionParticipant.session_id)
        .join(Quiz, Quiz.id == QuizSession.quiz_id)
        .join(TeachingAssignment, TeachingAssignment.id == Quiz.assignment_id)
        .join(User, User.id == SessionParticipant.student_id)
    )
    query = (
        query.where(TeachingAssignment.teacher_id == user.id)
        if user.role == "teacher"
        else query.where(SessionParticipant.student_id == user.id)
    )
    mapping = {
        "academic_year_id": TeachingAssignment.academic_year_id,
        "semester_id": TeachingAssignment.semester_id,
        "classroom_id": TeachingAssignment.classroom_id,
        "subject_id": TeachingAssignment.subject_id,
        "session_id": QuizSession.id,
        "student_id": SessionParticipant.student_id,
    }
    for name, column in mapping.items():
        if filters.get(name):
            query = query.where(column == filters[name])
    if filters.get("from_date"):
        query = query.where(QuizSession.opens_at >= filters["from_date"])
    if filters.get("to_date"):
        query = query.where(QuizSession.opens_at < filters["to_date"])
    if filters.get("assessment_type"):
        query = query.where(Quiz.assessment_type == filters["assessment_type"])
    query = query.order_by(QuizSession.opens_at.desc(), User.last_name, User.first_name)
    records = db.execute(query).all()
    participant_ids = [p.id for p, *_ in records]
    attempts = {
        a.participant_id: a
        for a in db.scalars(
            select(Attempt).where(Attempt.participant_id.in_(participant_ids))
        )
    }
    changes = defaultdict(list)
    for correction in db.scalars(
        select(GradeCorrection)
        .where(GradeCorrection.participant_id.in_(participant_ids))
        .order_by(GradeCorrection.created_at, GradeCorrection.id)
    ):
        changes[correction.participant_id].append(correction)
    sessions = {}
    rows = []
    for participant, session, quiz, assignment, student in records:
        attempt = attempts.get(participant.id)
        effective = effective_grade(
            db, participant, session, attempt, changes[participant.id]
        )
        if session.id not in sessions:
            sessions[session.id] = session_info(db, session)
        status = (
            "excused"
            if effective["excused"]
            else "corrected"
            if effective["corrected"] and effective["grade"]
            else attempt.status
            if attempt
            else participant.status
        )
        rows.append(
            {
                "participant_id": participant.id,
                "student_id": student.id,
                "student_name": student.first_name + " " + student.last_name,
                "session": sessions[session.id],
                "attempt_id": attempt.id if attempt else None,
                "status": status,
                **effective,
                "correction_history": [
                    {
                        "created_at": c.created_at,
                        "reason": c.reason,
                        "feedback": c.feedback,
                    }
                    for c in changes[participant.id]
                ],
                "counts_in_course": bool(
                    session.counts_for_credit
                    and effective["grade"]
                    and not effective["excused"]
                ),
            }
        )
    return rows


def course_totals(rows):
    groups = defaultdict(list)
    for row in rows:
        s = row["session"]
        groups[(str(s["academic_year_id"]), str(s["subject_id"]))].append(row)
    courses = []
    for (_, subject), entries in groups.items():
        included = [r for r in entries if r["counts_in_course"]]
        earned = sum(
            (Decimal(r["grade"]["earned_points"]) for r in included), Decimal(0)
        )
        possible = sum(
            (Decimal(r["grade"]["max_points"]) for r in included), Decimal(0)
        )
        letter, gp = (
            classify(earned, possible, DEFAULT_SCALE) if possible else (None, None)
        )
        courses.append(
            {
                "subject_id": subject,
                "subject_name": entries[0]["session"]["subject_name"],
                "academic_year_id": entries[0]["session"]["academic_year_id"],
                "academic_year": entries[0]["session"]["academic_year"],
                "earned_points": str(earned),
                "max_points": str(possible),
                "percentage": str(
                    (earned * 100 / possible).quantize(
                        Decimal(".000001"), rounding=ROUND_HALF_UP
                    )
                )
                if possible
                else None,
                "letter_grade": letter,
                "grade_points": str(gp) if gp is not None else None,
                "included_assessments": len(included),
                "missing": sum(r["status"] == "missing" for r in entries),
                "excused": sum(r["excused"] for r in entries),
                "excluded_practice": sum(
                    not r["session"]["counts_for_credit"] for r in entries
                ),
            }
        )
    # GPA is per academic year and equally weights completed subject aggregates.
    years = []
    for year in dict.fromkeys(str(c["academic_year_id"]) for c in courses):
        completed = [
            c
            for c in courses
            if str(c["academic_year_id"]) == year and c["grade_points"] is not None
        ]
        years.append(
            {
                "academic_year_id": year,
                "gpa": str(
                    (
                        sum((Decimal(c["grade_points"]) for c in completed), Decimal(0))
                        / len(completed)
                    ).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
                )
                if completed
                else None,
                "graded_subjects": len(completed),
                "provisional": True,
            }
        )
    return {
        "courses": courses,
        "years": years,
        "policy": "Course totals use earned/possible credit-bearing points, excluding excused and practice entries. The school default scale classifies course totals. Provisional GPA equally weights graded subjects within the selected year; it does not average quiz grade points.",
    }


def csv_text(rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Student",
            "Academic year",
            "Semester",
            "Classroom",
            "Subject",
            "Assessment",
            "Type",
            "Status",
            "Earned",
            "Possible",
            "Percentage",
            "Letter",
            "Credit",
            "Corrected",
        ]
    )

    def safe(value):
        value = str(value)
        return (
            "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
        )

    for r in rows:
        s = r["session"]
        g = r["grade"] or {}
        writer.writerow(
            [
                safe(v)
                for v in [
                    r["student_name"],
                    s["academic_year"],
                    s["semester_number"],
                    s["classroom_name"],
                    s["subject_name"],
                    s["title"],
                    s["assessment_type"],
                    r["status"],
                    g.get("earned_points", ""),
                    g.get("max_points", ""),
                    g.get("percentage", ""),
                    g.get("letter_grade", ""),
                    r["counts_in_course"],
                    r["corrected"],
                ]
            ]
        )
    return output.getvalue()
