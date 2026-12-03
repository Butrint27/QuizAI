"""Explicitly copy reviewed development content; preserve the original closed run.
This is verification setup, not a claim of fresh AI inference or a production clone API.
"""

import json
import shutil
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.session import transaction
from app.modules.audit.models import AuditLog
from app.modules.quizzes.models import Question, QuestionOption
from scripts.verify_workflow import REPORT, STATE, api, login, record, save


def main():
    state = json.loads(STATE.read_text())
    teacher = login(state["teacher"])
    try:
        if not state.get("corrected_quiz_id"):
            source_id = state["quiz_id"]
            if REPORT.exists():
                shutil.copyfile(
                    REPORT, REPORT.with_name("workflow-original-report.json")
                )
            with transaction() as session:
                original = session.scalars(
                    select(Question)
                    .where(Question.quiz_id == UUID(source_id))
                    .options(selectinload(Question.options))
                    .order_by(Question.position)
                ).all()
            created = api(
                teacher,
                "POST",
                "/quizzes",
                {
                    "assignment_id": state["assignment_id"],
                    "title": f"QuizAI Development Verification {state['run_id']} — curriculum corrected",
                    "description": "Explicit development copy of already generated/reviewed content. Original closed assessment retained. No new AI inference claimed.",
                    "difficulty": "easy",
                    "language": "en",
                    "question_count": 3,
                    "max_points": "10.00",
                    "chapter_ids": state["chapter_ids"],
                    "topic_ids": state["topic_ids"],
                },
                201,
            ).json()
            with transaction() as session:
                for source in original:
                    question = Question(
                        id=uuid4(),
                        quiz_id=UUID(created["id"]),
                        subject_id=source.subject_id,
                        chapter_id=source.chapter_id,
                        topic_id=source.topic_id,
                        chapter_title=source.chapter_title,
                        topic_title=source.topic_title,
                        text=source.text,
                        explanation=source.explanation,
                        difficulty=source.difficulty,
                        position=source.position,
                        is_approved=False,
                        generation_metadata={
                            "copied_from_quiz_id": source_id,
                            "copied_from_question_id": str(source.id),
                            "source_generation": source.generation_metadata,
                        },
                    )
                    session.add(question)
                    session.flush()
                    for option in source.options:
                        session.add(
                            QuestionOption(
                                question_id=question.id,
                                text=option.text,
                                position=option.position,
                                is_correct=option.is_correct,
                            )
                        )
                session.add(
                    AuditLog(
                        actor_id=UUID(state["teacher"]["id"]),
                        action="development_assessment_copied",
                        resource_type="quiz",
                        resource_id=UUID(created["id"]),
                        details={
                            "source_quiz_id": source_id,
                            "fictional_development_record": True,
                        },
                    )
                )
            state["source_quiz_id"] = source_id
            state["quiz_id"] = created["id"]
            state["corrected_quiz_id"] = created["id"]
            state["stage"] = "reviewed"
            save(state)
        quiz = api(teacher, "GET", f"/quizzes/{state['quiz_id']}").json()
        if quiz["published_at"]:
            print(
                "Corrected development assessment already published; preserved without changes."
            )
            return
        for index, question in enumerate(quiz["questions"]):
            selected = 1 if index == 2 else 0
            api(
                teacher,
                "PUT",
                f"/quizzes/{state['quiz_id']}/questions/{question['id']}",
                {
                    "chapter_id": state["chapter_ids"][selected],
                    "topic_id": state["topic_ids"][selected],
                    "text": question["text"],
                    "explanation": question["explanation"],
                    "difficulty": question["difficulty"],
                    "options": [o["text"] for o in question["options"]],
                    "correct_answer_index": next(
                        i for i, o in enumerate(question["options"]) if o["is_correct"]
                    ),
                    "is_approved": True,
                },
            )
        corrected = api(teacher, "GET", f"/quizzes/{state['quiz_id']}").json()
        assert [q["chapter_id"] for q in corrected["questions"]] == [
            state["chapter_ids"][0],
            state["chapter_ids"][0],
            state["chapter_ids"][1],
        ]
        record(
            state,
            "Draft teacher correction verified WWI/WWII question mappings; original closed assessment preserved",
        )
    finally:
        teacher.close()


if __name__ == "__main__":
    main()
