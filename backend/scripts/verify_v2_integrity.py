"""Read-only checks against the existing quizai DB; never creates or resets records."""

import json
from pathlib import Path

from sqlalchemy import text

from app.db.session import transaction
from app.main import app

ROOT = Path(__file__).resolve().parents[2]


def main():
    with transaction() as db:
        checks = {
            "no_duplicate_attempts": db.execute(
                text(
                    "SELECT session_id,student_id FROM attempts GROUP BY session_id,student_id HAVING count(*)>1"
                )
            ).first()
            is None,
            "no_duplicate_answers": db.execute(
                text(
                    "SELECT attempt_id,question_id FROM answers GROUP BY attempt_id,question_id HAVING count(*)>1"
                )
            ).first()
            is None,
            "one_approved_class_per_student_year": db.execute(
                text(
                    "SELECT student_id,academic_year_id FROM enrollments WHERE status='approved' GROUP BY student_id,academic_year_id HAVING count(*)>1"
                )
            ).first()
            is None,
            "shared_class_identity_unique": db.execute(
                text(
                    "SELECT lower(btrim(name)),academic_year_id FROM classrooms GROUP BY lower(btrim(name)),academic_year_id HAVING count(*)>1"
                )
            ).first()
            is None,
            "two_semesters_per_year": db.execute(
                text(
                    "SELECT y.id FROM academic_years y LEFT JOIN semesters s ON s.academic_year_id=y.id GROUP BY y.id HAVING count(s.id)<>2"
                )
            ).first()
            is None,
            "released_results_complete": db.execute(
                text(
                    "SELECT id FROM attempts WHERE status<>'in_progress' AND (letter_grade IS NULL OR earned_points IS NULL OR submitted_at IS NULL OR grade_points IS NULL)"
                )
            ).first()
            is None,
            "missing_does_not_invent_attempt": db.execute(
                text(
                    "SELECT p.id FROM session_participants p JOIN attempts a ON a.participant_id=p.id WHERE p.status='missing'"
                )
            ).first()
            is None,
            "answers_share_attempt_question_scope": db.execute(
                text(
                    "SELECT a.id FROM answers a JOIN attempts t ON t.id=a.attempt_id JOIN questions q ON q.id=a.question_id WHERE q.quiz_id<>t.quiz_id"
                )
            ).first()
            is None,
            "no_stuck_generation_jobs": db.execute(
                text(
                    "SELECT id FROM ai_generation_jobs WHERE status IN ('queued','loading','generating','validating')"
                )
            ).first()
            is None,
        }
        counts = {
            table: db.scalar(text("SELECT count(*) FROM " + table))
            for table in [
                "users",
                "classrooms",
                "teaching_assignments",
                "enrollments",
                "quizzes",
                "questions",
                "quiz_sessions",
                "session_participants",
                "attempts",
                "answers",
                "grade_corrections",
                "ai_generation_jobs",
            ]
        }
        tables = db.execute(
            text(
                "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'"
            )
        ).scalar_one()
        revision = db.scalar(text("SELECT version_num FROM alembic_version"))
    out = ROOT / "docs/verification/v2-phase11"
    out.mkdir(parents=True, exist_ok=True)
    (out / "database-integrity.json").write_text(
        json.dumps(
            {
                "checks": {k: "PASS" if v else "FAIL" for k, v in checks.items()},
                "counts": counts,
                "public_tables_including_alembic": tables,
                "revision": revision,
            },
            indent=2,
        )
        + "\n"
    )
    (ROOT / "docs/v2-openapi.json").write_text(
        json.dumps(app.openapi(), indent=2) + "\n"
    )
    assert all(checks.values()), checks
    print(
        json.dumps(
            {
                "checks": {k: "PASS" for k in checks},
                "tables": tables,
                "revision": revision,
            }
        )
    )


if __name__ == "__main__":
    main()
