import re

from app.core.text import reject_obvious_language_mismatch
from app.modules.ai.schemas import GeneratedBatch


def normalized(value: str) -> str:
    return re.sub(r"\W+", " ", value.casefold()).strip()


def validate_batch(
    raw: str,
    count: int,
    scope: list[dict],
    existing: set[str],
    language: str | None = None,
    difficulty: str | None = None,
) -> GeneratedBatch:
    batch = GeneratedBatch.model_validate_json(raw)
    if len(batch.questions) != count:
        raise ValueError("Unexpected question count.")
    allowed = {(item["chapter_id"], item["topic_id"]) for item in scope}
    seen = set(existing)
    for question in batch.questions:
        if language is not None and question.language != language:
            raise ValueError(
                "Generated language declaration does not match the requested language."
            )
        if language is not None:
            reject_obvious_language_mismatch(question.text, language)
        if difficulty not in (None, "mixed") and question.difficulty != difficulty:
            raise ValueError("Generated difficulty does not match the request.")
        if (
            str(question.chapter_id),
            str(question.topic_id) if question.topic_id else None,
        ) not in allowed:
            raise ValueError("Question outside curriculum scope.")
        key = normalized(question.text)
        if not key or key in seen:
            raise ValueError("Duplicate question.")
        seen.add(key)
        if len({normalized(o) for o in question.options}) != 4:
            raise ValueError("Duplicate options.")
    return batch
