import json
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest

from app.modules.ai.client import OllamaClient, OllamaFailure
from app.modules.ai.validators import validate_batch


def fixture():
    chapter = str(uuid4())
    scope = [{"chapter_id": chapter, "topic_id": None}]
    question = {
        "chapter_id": chapter,
        "topic_id": None,
        "text": "In which year did World War II end?",
        "explanation": "The war ended in 1945.",
        "difficulty": "easy",
        "options": ["1942", "1943", "1944", "1945"],
        "correct_answer_index": 3,
    }
    return scope, question


def test_valid_generation():
    scope, q = fixture()
    assert (
        len(validate_batch(json.dumps({"questions": [q]}), 1, scope, set()).questions)
        == 1
    )


@pytest.mark.parametrize(
    "case", ["duplicate", "scope", "count", "options", "index", "approval"]
)
def test_invalid_generation_rejected(case):
    scope, q = fixture()
    existing = set()
    count = 1
    if case == "duplicate":
        existing = {q["text"].lower().replace("?", "")}
    if case == "scope":
        q["chapter_id"] = str(uuid4())
    if case == "count":
        count = 2
    if case == "options":
        q["options"] = ["1945", " 1945 ", "1944", "1943"]
    if case == "index":
        q["correct_answer_index"] = 4
    if case == "approval":
        q["is_approved"] = True
    with pytest.raises(ValueError):
        validate_batch(json.dumps({"questions": [q]}), count, scope, existing)


def test_ollama_timeout_is_safe(settings):
    client = OllamaClient(settings)
    try:
        with (
            patch.object(
                client.client,
                "post",
                side_effect=httpx.ReadTimeout("credential-sentinel"),
            ),
            pytest.raises(OllamaFailure) as error,
        ):
            client.generate(
                {
                    "subject": "History",
                    "grade_level": 10,
                    "difficulty": "easy",
                    "language": "English",
                    "scope": [],
                },
                1,
                [],
            )
        assert "credential-sentinel" not in str(error.value)
    finally:
        client.close()
