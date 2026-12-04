"""Prepare only new, clearly labelled scheduling fixtures; existing rows are read-only."""

import argparse
import json
import secrets
import sys
from pathlib import Path
from uuid import UUID, uuid4

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "backend"))
from app.db.session import transaction
from app.modules.quizzes.models import Question, QuestionOption, Quiz
from app.modules.quizzes.schemas import QuizInput
from app.modules.quizzes.service import create_quiz

source = json.loads((root / "backend/.env.critical-acceptance").read_text())
path = root / "backend/.env.scheduling-verification"
parser = argparse.ArgumentParser()
parser.add_argument(
    "--new-run",
    action="store_true",
    help="Prepare a new set of six scheduling-only fixtures",
)
args = parser.parse_args()
if path.exists() and not args.new_run:
    print("Existing scheduling fixture state retained.")
    sys.exit()
state = {
    "run": secrets.token_hex(4),
    "teacher": source["teacher"],
    "student": source["student"],
    "quizzes": {},
}
with transaction() as session:
    baseline = session.get(Quiz, UUID(source["quiz_id"]))
    assert baseline.title.startswith("QuizAI UI Acceptance")
    template = baseline.questions[0]
    assert template.is_approved
    for browser in ("firefox", "chromium"):
        for mode in ("immediate", "scheduled", "preview"):
            quiz = create_quiz(
                session,
                baseline.teacher_id,
                QuizInput(
                    assignment_id=baseline.assignment_id,
                    title=f"QuizAI Scheduling Dev {state['run']} {browser} {mode}",
                    language="en",
                    difficulty="easy",
                    question_count=1,
                    max_points="10",
                    chapter_ids=list({t.chapter_id for t in baseline.topics}),
                    topic_ids=[t.topic_id for t in baseline.topics if t.topic_id],
                ),
            )
            question = Question(
                id=uuid4(),
                quiz_id=quiz.id,
                subject_id=quiz.subject_id,
                chapter_id=template.chapter_id,
                topic_id=template.topic_id,
                chapter_title=template.chapter_title,
                topic_title=template.topic_title,
                text=template.text,
                explanation=template.explanation,
                difficulty=template.difficulty,
                position=1,
                is_approved=True,
                generation_metadata={
                    "test_fixture": "scheduling-only copied from reviewed fictional assessment"
                },
            )
            session.add(question)
            session.flush()
            for option in template.options:
                session.add(
                    QuestionOption(
                        question_id=question.id,
                        text=option.text,
                        position=option.position,
                        is_correct=option.is_correct,
                    )
                )
            quiz.status = "under_review"
            state["quizzes"][browser + "_" + mode] = str(quiz.id)
path.write_text(json.dumps(state, indent=2))
path.chmod(0o600)
print(
    "Created six new scheduling-only draft fixtures; existing academic records unchanged."
)
