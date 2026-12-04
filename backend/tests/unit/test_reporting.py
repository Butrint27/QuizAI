from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.grading.reporting import course_totals, csv_text
from app.modules.grading.router import CorrectionInput, ScaleInput


def entry(subject, earned, maximum, **kwargs):
    return {
        "session": {
            "academic_year_id": "year",
            "subject_id": subject,
            "subject_name": subject,
            "academic_year": "2026/27",
            "semester_number": 1,
            "classroom_name": "A1",
            "title": "Quiz",
            "assessment_type": "quiz",
            "counts_for_credit": True,
        },
        "grade": {
            "earned_points": str(earned),
            "max_points": str(maximum),
            "percentage": "80",
            "letter_grade": "B-",
        },
        "counts_in_course": True,
        "status": "submitted",
        "excused": False,
        "corrected": False,
        "student_name": "Student",
        **kwargs,
    }


def test_gpa_uses_equally_weighted_subject_totals_not_quiz_grade_points():
    rows = [entry("History", 10, 10), entry("Math", 5, 10), entry("Math", 50, 50)]
    report = course_totals(rows)
    assert report["courses"][1]["letter_grade"] == "A-"
    assert report["years"][0]["gpa"] == "3.85"


def test_practice_excused_and_missing_do_not_create_zero_points():
    rows = [
        entry("History", 8, 10),
        entry("History", 0, 10, counts_in_course=False),
        entry("History", 0, 10, counts_in_course=False, excused=True, status="excused"),
        entry("History", 0, 10, counts_in_course=False, grade=None, status="missing"),
    ]
    course = course_totals(rows)["courses"][0]
    assert (
        course["earned_points"] == "8"
        and course["max_points"] == "10"
        and course["letter_grade"] == "B-"
    )
    assert course["missing"] == 1 and course["excused"] == 1


def test_csv_neutralizes_spreadsheet_formula_in_user_content():
    assert "'=HYPERLINK" in csv_text(
        [entry("History", 8, 10, student_name="=HYPERLINK")]
    )


@pytest.mark.parametrize(
    "thresholds",
    [
        [
            {"minimum": "NaN", "letter": "A", "points": "4"},
            {"minimum": "0", "letter": "F", "points": "0"},
        ],
        [
            {"minimum": "60", "letter": "A", "points": "4"},
            {"minimum": "1", "letter": "F", "points": "0"},
        ],
        [
            {"minimum": "90", "letter": "A", "points": "4"},
            {"minimum": "0", "letter": "A", "points": "0"},
        ],
    ],
)
def test_invalid_policies_rejected(thresholds):
    with pytest.raises(ValidationError):
        ScaleInput(name="Invalid", thresholds=thresholds)


def test_correction_reason_and_excusal_consistency():
    with pytest.raises(ValidationError):
        CorrectionInput(reason="   ")
    with pytest.raises(ValidationError):
        CorrectionInput(reason="Excused", excused=True, earned_points=Decimal(2))


def test_correction_projection_never_mutates_original_attempt():
    from types import SimpleNamespace

    from app.modules.grading.effective import effective_grade

    a = SimpleNamespace(
        status="submitted",
        earned_points=Decimal(8),
        max_points=Decimal(10),
        percentage=Decimal(80),
        letter_grade="B-",
        grade_points=Decimal("2.7"),
        correct_count=8,
        incorrect_count=1,
        unanswered_count=1,
    )
    p = SimpleNamespace(id="participant", status="eligible")
    session = SimpleNamespace(
        max_points=Decimal(10),
        grading_policy=__import__(
            "app.modules.grading.service", fromlist=["DEFAULT_SCALE"]
        ).DEFAULT_SCALE,
    )
    correction = SimpleNamespace(excused=False, earned_points=Decimal("9.30"))
    assert (
        effective_grade(None, p, session, a, [correction])["grade"]["letter_grade"]
        == "A"
    )
    assert a.letter_grade == "B-" and a.earned_points == 8
    assert (
        effective_grade(
            None, p, session, a, [SimpleNamespace(excused=True, earned_points=None)]
        )["grade"]
        is None
    )
    assert (
        effective_grade(
            None, p, session, a, [SimpleNamespace(excused=False, earned_points=None)]
        )["grade"]["letter_grade"]
        == "B-"
    )
