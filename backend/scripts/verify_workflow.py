"""Explicit, persistent fictional development workflow. No resets or cleanup deletes.
Private credentials/state stay in ignored backend/.env.workflow (0600).
"""

import argparse
import csv
import io
import json
import os
import secrets
import time
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
from sqlalchemy import func, select

from app.core.config import ROOT, Settings
from app.core.security import hash_password
from app.db.session import transaction
from app.modules.academics.models import (
    AcademicYear,
    SchoolClass,
    Subject,
    TeachingAssignment,
)
from app.modules.attempts.models import Attempt
from app.modules.attempts.scoring import calculate_score
from app.modules.audit.models import AuditLog
from app.modules.results.models import Result
from app.modules.users.models import User
from scripts.configure_academics import Configuration, configure

STATE = ROOT / ".env.workflow"
REPORT = ROOT.parent / "docs/verification/workflow-report.json"


def save(state):
    temporary = STATE.with_name(STATE.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        json.dump(state, stream, indent=2)
    temporary.replace(STATE)


def record(state, step):
    state.setdefault("passed", [])
    if step not in state["passed"]:
        state["passed"].append(step)
    save(state)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(
        json.dumps(
            {
                "run_id": state["run_id"],
                "fictional_records": True,
                "quiz_id": state.get("quiz_id"),
                "source_quiz_id": state.get("source_quiz_id"),
                "new_inference_for_corrected_copy": False
                if state.get("source_quiz_id")
                else None,
                "passed": state["passed"],
                "stage": state.get("stage", "preparing"),
            },
            indent=2,
        )
        + "\n"
    )
    print("PASS:", step, flush=True)


def api(client, method, path, body=None, expected=200):
    headers = {"Origin": "http://localhost:5173"}
    token = client.cookies.get("quizai_csrf")
    if token:
        headers["X-CSRF-Token"] = token
    response = client.request(method, path, json=body, headers=headers)
    if response.status_code != expected:
        raise RuntimeError(
            f"Workflow check failed: {method} {path} returned {response.status_code}; expected {expected}. Details withheld."
        )
    return response


def login(identity):
    client = httpx.Client(base_url="http://localhost:8000/api/v1", timeout=20)
    api(
        client,
        "POST",
        "/auth/login",
        {"email": identity["email"], "password": identity["password"]},
    )
    return client


def ensure_private_fields_absent(value):
    forbidden = {
        "is_correct",
        "correct_answer_index",
        "explanation",
        "earned_points",
        "accuracy",
        "correct_count",
        "rank",
    }
    if isinstance(value, dict):
        assert not forbidden.intersection(value)
        for item in value.values():
            ensure_private_fields_absent(item)
    elif isinstance(value, list):
        for item in value:
            ensure_private_fields_absent(item)


def prepare():
    if STATE.exists():
        state = json.loads(STATE.read_text())
    else:
        run_id = secrets.token_hex(4)
        state = {
            "run_id": run_id,
            "teacher": {
                "email": f"quizai.dev.teacher.{run_id}@example.com",
                "password": secrets.token_urlsafe(24),
            },
            "students": [
                {
                    "email": f"quizai.dev.student{i}.{run_id}@gmail.com",
                    "password": secrets.token_urlsafe(24),
                }
                for i in (1, 2)
            ],
        }
        save(state)
    if state.get("quiz_id"):
        print(
            "Existing development draft preserved; private state is ready.", flush=True
        )
        return state
    with transaction() as session:
        teacher = session.scalar(
            select(User).where(User.email == state["teacher"]["email"])
        )
        if teacher is None:
            teacher = User(
                id=uuid4(),
                first_name="QuizAI Dev",
                last_name="Teacher " + state["run_id"],
                email=state["teacher"]["email"],
                password_hash=hash_password(state["teacher"]["password"]),
                role="teacher",
            )
            session.add(teacher)
            session.flush()
            session.add(
                AuditLog(
                    actor_id=teacher.id,
                    action="development_teacher_created",
                    resource_type="user",
                    resource_id=teacher.id,
                    details={
                        "fictional_development_record": True,
                        "run_id": state["run_id"],
                    },
                )
            )
        assert teacher.role == "teacher" and teacher.first_name == "QuizAI Dev"
        state["teacher"]["id"] = str(teacher.id)
    record(state, "Controlled fictional teacher creation")
    year_name = "QuizAI Development " + state["run_id"]
    period = {
        "name": year_name,
        "starts_on": str(date(2026, 1, 1)),
        "ends_on": str(date(2027, 1, 1)),
    }
    configure(
        Configuration.model_validate(
            {
                "academic_year": period,
                "semester": {**period, "name": "Development semester"},
                "classes": [{"name": "A1", "grade_level": 10}],
                "subjects": ["History"],
                "assignments": [
                    {
                        "teacher_email": state["teacher"]["email"],
                        "class_name": "A1",
                        "subject_name": "History",
                    }
                ],
            }
        )
    )
    with transaction() as session:
        year = session.scalar(
            select(AcademicYear).where(AcademicYear.name == year_name)
        )
        school_class = session.scalar(
            select(SchoolClass).where(
                SchoolClass.academic_year_id == year.id, SchoolClass.name == "A1"
            )
        )
        subject = session.scalar(select(Subject).where(Subject.name == "History"))
        assignment = session.scalar(
            select(TeachingAssignment).where(
                TeachingAssignment.teacher_id == state["teacher"]["id"],
                TeachingAssignment.class_id == school_class.id,
                TeachingAssignment.subject_id == subject.id,
            )
        )
        state.update(
            class_id=str(school_class.id),
            subject_id=str(subject.id),
            assignment_id=str(assignment.id),
        )
    record(state, "A1, History and scoped teaching assignment")
    teacher = login(state["teacher"])
    anonymous = httpx.Client(base_url="http://localhost:8000/api/v1", timeout=20)
    try:
        available = api(anonymous, "GET", "/auth/classes").json()
        assert any(c["id"] == state["class_id"] for c in available)
        for index, identity in enumerate(state["students"]):
            if "id" not in identity:
                payload = {
                    "first_name": "QuizAI Dev",
                    "last_name": f"Student {index + 1} " + state["run_id"],
                    "email": identity["email"],
                    "password": identity["password"],
                    "password_confirmation": identity["password"],
                    "class_id": state["class_id"],
                }
                identity["id"] = api(
                    anonymous, "POST", "/auth/register", payload, 201
                ).json()["id"]
                save(state)
        record(state, "Two fictional students registered against the real class")
        enrollment_rows = api(teacher, "GET", "/academics/enrollments").json()
        for identity in state["students"]:
            enrollment = next(
                e for e in enrollment_rows if e["student"]["id"] == identity["id"]
            )
            if enrollment["status"] == "pending":
                api(
                    teacher,
                    "POST",
                    f"/academics/enrollments/{enrollment['id']}/decision",
                    {"approve": True},
                )
        record(state, "Teacher enrollment approval")
        with transaction() as session:
            from app.modules.curriculum.models import Chapter

            position = (
                session.scalar(
                    select(func.max(Chapter.position)).where(
                        Chapter.subject_id == state["subject_id"]
                    )
                )
                or 0
            ) + 1
        chapters = state.setdefault("chapter_ids", [])
        topics = state.setdefault("topic_ids", [])
        for index, (title, topic) in enumerate(
            [
                ("World War I", "Causes and military alliances"),
                ("World War II", "Major events and consequences"),
            ]
        ):
            if len(chapters) <= index:
                chapter = api(
                    teacher,
                    "POST",
                    "/curriculum/chapters",
                    {
                        "subject_id": state["subject_id"],
                        "title": f"{title} [QuizAI Dev {state['run_id']}]",
                        "position": position + index,
                    },
                    201,
                ).json()
                chapters.append(chapter["id"])
                save(state)
            if len(topics) <= index:
                generated = api(
                    teacher,
                    "POST",
                    f"/curriculum/chapters/{chapters[index]}/topics",
                    {"title": topic, "position": 0},
                    201,
                ).json()
                topics.append(generated["id"])
                save(state)
            api(
                teacher,
                "PUT",
                "/curriculum/progress",
                {
                    "class_id": state["class_id"],
                    "chapter_id": chapters[index],
                    "topic_id": topics[index],
                    "is_completed": True,
                },
            )
        record(state, "World War I/II chapters, topics and class-specific completion")
        draft = api(
            teacher,
            "POST",
            "/quizzes",
            {
                "assignment_id": state["assignment_id"],
                "title": f"QuizAI Development Verification {state['run_id']}",
                "difficulty": "easy",
                "language": "en",
                "question_count": 3,
                "max_points": "10.00",
                "chapter_ids": chapters,
                "topic_ids": topics,
            },
            201,
        ).json()
        state["quiz_id"] = draft["id"]
        state["stage"] = "prepared"
        record(state, "Curriculum-specific assessment draft created")
        student = login(state["students"][0])
        try:
            api(student, "GET", f"/quizzes/{state['quiz_id']}", expected=403)
            assert not any(
                q["id"] == state["quiz_id"]
                for q in api(student, "GET", "/student/quizzes").json()
            )
            record(state, "Teacher-only access and unpublished quiz privacy")
        finally:
            student.close()
    finally:
        teacher.close()
        anonymous.close()
    return state


def generate_review(state):
    from app.modules.ai.client import OllamaClient
    from app.workers.generation import inference_slot, run_once

    settings = Settings()
    teacher = login(state["teacher"])
    client = OllamaClient(settings)
    try:
        quiz_id = state["quiz_id"]
        detail = api(teacher, "GET", f"/quizzes/{quiz_id}").json()
        if not detail["questions"]:
            if state.get("job_id"):
                previous = api(teacher, "GET", f"/ai/jobs/{state['job_id']}").json()
                if previous["status"] == "failed":
                    job = api(
                        teacher, "POST", f"/ai/jobs/{state['job_id']}/retry", {}, 202
                    ).json()
                else:
                    raise RuntimeError(
                        "Existing job is not failed; refusing duplicate work."
                    )
            else:
                job = api(
                    teacher, "POST", f"/ai/quizzes/{quiz_id}/jobs", {}, 202
                ).json()
            state["job_id"] = job["id"]
            save(state)
            with inference_slot() as acquired:
                assert acquired, (
                    "Another QuizAI generation worker owns the inference slot."
                )
                assert run_once(client, str(uuid4()), settings, target_job_id=job["id"])
            finished = api(teacher, "GET", f"/ai/jobs/{job['id']}").json()
            if finished["status"] != "completed":
                state["stage"] = "blocked_generation"
                record(
                    state,
                    "Generation failure safely reported; no fake questions substituted",
                )
                raise RuntimeError(
                    "Real question generation is blocked; inspect the saved job status."
                )
        detail = api(teacher, "GET", f"/quizzes/{quiz_id}").json()
        assert len(detail["questions"]) == 3
        record(state, "Real Ollama job completed and validated questions persisted")
        if "Individual regeneration preserves other questions" not in state.get(
            "passed", []
        ):
            target = detail["questions"][-1]
            preserved = detail["questions"][:-1]
            previous_id = state.get("regeneration_job_id")
            if (
                previous_id
                and api(teacher, "GET", f"/ai/jobs/{previous_id}").json()["status"]
                == "failed"
            ):
                regenerated = api(
                    teacher, "POST", f"/ai/jobs/{previous_id}/retry", {}, 202
                ).json()
            else:
                regenerated = api(
                    teacher,
                    "POST",
                    f"/ai/quizzes/{quiz_id}/jobs",
                    {"question_id": target["id"]},
                    202,
                ).json()
            state["regeneration_job_id"] = regenerated["id"]
            save(state)
            with inference_slot() as acquired:
                assert acquired
                assert run_once(
                    client, str(uuid4()), settings, target_job_id=regenerated["id"]
                )
            regeneration_status = api(
                teacher, "GET", f"/ai/jobs/{regenerated['id']}"
            ).json()
            if regeneration_status["status"] != "completed":
                raise RuntimeError(
                    "Individual real regeneration failed; no publication performed."
                )
            detail = api(teacher, "GET", f"/quizzes/{quiz_id}").json()
            assert detail["questions"][:-1] == preserved
            assert detail["questions"][-1]["id"] == target["id"]
            assert detail["questions"][-1]["text"] != target["text"]
            record(state, "Individual regeneration preserves other questions")
        for q in detail["questions"]:
            assert (
                len(q["options"]) == 4
                and sum(o["is_correct"] for o in q["options"]) == 1
            )
            payload = {
                "text": q["text"],
                "explanation": q["explanation"]
                + " Reviewed in the explicit development workflow.",
                "difficulty": q["difficulty"],
                "options": [o["text"] for o in q["options"]],
                "correct_answer_index": next(
                    i for i, o in enumerate(q["options"]) if o["is_correct"]
                ),
                "is_approved": True,
            }
            api(teacher, "PUT", f"/quizzes/{quiz_id}/questions/{q['id']}", payload)
        state["stage"] = "reviewed"
        record(state, "Question validity, teacher editing and explicit approval")
    finally:
        teacher.close()
        client.close()


def complete(state):
    from app.workers.finalization import run_once

    quiz_id = state["quiz_id"]
    teacher = login(state["teacher"])
    students = [login(s) for s in state["students"]]
    try:
        detail = api(teacher, "GET", f"/quizzes/{quiz_id}").json()
        if detail["published_at"]:
            raise RuntimeError(
                "This development assessment is already published; no schedule/history will be overwritten."
            )
        opens = datetime.now(UTC) + timedelta(seconds=4)
        closes = opens + timedelta(seconds=20)
        api(
            teacher,
            "POST",
            f"/quizzes/{quiz_id}/publish",
            {"opens_at": opens.isoformat(), "closes_at": closes.isoformat()},
        )
        api(students[0], "POST", f"/quizzes/{quiz_id}/attempts", expected=409)
        record(state, "Publication and pre-opening access rejection")
        time.sleep(max(0, (opens - datetime.now(UTC)).total_seconds() + 0.1))
        attempts = [
            api(c, "POST", f"/quizzes/{quiz_id}/attempts").json() for c in students
        ]
        state["attempt_ids"] = [a["id"] for a in attempts]
        save(state)
        documents = [
            api(c, "GET", f"/attempts/{a['id']}").json()
            for c, a in zip(students, attempts, strict=True)
        ]
        assert documents[0]["questions"] == documents[1]["questions"]
        for document in documents:
            ensure_private_fields_absent(document)
        correct = {
            q["id"]: next(o["id"] for o in q["options"] if o["is_correct"])
            for q in detail["questions"]
        }
        api(
            students[0],
            "PUT",
            f"/attempts/{attempts[0]['id']}/answers/{documents[0]['questions'][0]['id']}",
            {
                "selected_option_id": correct[documents[0]["questions"][1]["id"]],
                "expected_revision": 0,
            },
            expected=422,
        )
        for i, c in enumerate(students):
            selected = (
                documents[i]["questions"][:2]
                if i == 0
                else documents[i]["questions"][-1:]
            )
            for question in selected:
                api(
                    c,
                    "PUT",
                    f"/attempts/{attempts[i]['id']}/answers/{question['id']}",
                    {
                        "selected_option_id": correct[question["id"]],
                        "expected_revision": 0,
                    },
                )
        record(
            state,
            "Identical questions/options, correctness redaction and answer autosave",
        )
        refreshed = login(state["students"][0])
        try:
            restored = api(refreshed, "GET", f"/attempts/{attempts[0]['id']}").json()
            assert len(restored["answers"]) == 2
            assert (
                restored["deadline_at"] == documents[0]["deadline_at"]
                and restored["started_at"] == documents[0]["started_at"]
            )
            assert (
                api(refreshed, "POST", f"/quizzes/{quiz_id}/attempts").json()["id"]
                == attempts[0]["id"]
            )
        finally:
            refreshed.close()
        api(students[1], "GET", f"/attempts/{attempts[0]['id']}", expected=404)
        api(students[0], "POST", f"/attempts/{attempts[0]['id']}/submit")
        q = documents[0]["questions"][0]
        api(
            students[0],
            "PUT",
            f"/attempts/{attempts[0]['id']}/answers/{q['id']}",
            {"selected_option_id": correct[q["id"]], "expected_revision": 1},
            expected=409,
        )
        locked = api(students[0], "GET", f"/attempts/{attempts[0]['id']}/result").json()
        ensure_private_fields_absent(locked)
        assert locked["status"] == "locked"
        assert api(teacher, "GET", f"/results?quiz_id={quiz_id}").json() == []
        assert (
            api(teacher, "GET", f"/quizzes/{quiz_id}/report").json()["status"]
            == "locked"
        )
        early_export = api(teacher, "GET", f"/results/export?quiz_id={quiz_id}")
        assert list(csv.DictReader(io.StringIO(early_export.text))) == []
        assert (
            api(teacher, "GET", f"/results/summary?quiz_id={quiz_id}").json()[
                "assessments"
            ]
            == 0
        )
        api(students[0], "GET", "/results/export", expected=403)
        record(
            state,
            "Refresh/reauthentication recovery, one attempt, early submission and private locked results",
        )
        time.sleep(max(0, (closes - datetime.now(UTC)).total_seconds() + 0.1))
        q = documents[1]["questions"][-1]
        api(
            students[1],
            "PUT",
            f"/attempts/{attempts[1]['id']}/answers/{q['id']}",
            {"selected_option_id": correct[q["id"]], "expected_revision": 1},
            expected=409,
        )
        assert run_once(target_quiz_id=quiz_id)
        assert not run_once(target_quiz_id=quiz_id)
        for i, c in enumerate(students):
            result = api(c, "GET", f"/attempts/{attempts[i]['id']}/result").json()
            expected = calculate_score(
                3, 2 if i == 0 else 1, 2 if i == 0 else 1, Decimal("10.00")
            )
            assert (
                result["status"] == "released"
                and Decimal(result["earned_points"]) == expected.earned_points
            )
            assert Decimal(result["accuracy"]) == expected.accuracy
        with transaction() as session:
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(Result)
                    .join(Attempt)
                    .where(Attempt.quiz_id == quiz_id)
                )
                == 2
            )
        record(
            state,
            "Deadline rejection, automatic saved-answer finalization, idempotency and Decimal scoring",
        )
        results = api(teacher, "GET", f"/results?quiz_id={quiz_id}&sort=highest").json()
        assert len(results) == 2 and Decimal(results[0]["earned_points"]) == Decimal(
            "6.67"
        )
        summary = api(teacher, "GET", f"/results/summary?quiz_id={quiz_id}").json()
        assert summary["assessments"] == 2 and Decimal(
            summary["earned_points"]
        ) == Decimal("10.00")
        report = api(teacher, "GET", f"/quizzes/{quiz_id}/report").json()
        assert report["participants"] == 2 and report["absent"] == 0
        exported = api(teacher, "GET", f"/results/export?quiz_id={quiz_id}")
        assert len(list(csv.DictReader(io.StringIO(exported.text)))) == 2
        api(students[1], "GET", f"/attempts/{attempts[0]['id']}/result", expected=404)
        assert len(api(students[0], "GET", f"/results?quiz_id={quiz_id}").json()) == 1
        state["stage"] = "complete"
        record(
            state,
            "Released teacher/student history, filters/rankings/points, CSV and cross-student privacy",
        )
    finally:
        teacher.close()
        for c in students:
            c.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--complete", action="store_true")
    args = parser.parse_args()
    state = prepare() if args.prepare else json.loads(STATE.read_text())
    if args.generate:
        generate_review(state)
    if args.complete:
        complete(state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
