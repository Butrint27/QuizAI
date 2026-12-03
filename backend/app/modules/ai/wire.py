"""Compact model-facing schema; database identities never need to be generated."""

import json

from app.modules.ai.schemas import GeneratedBatch


def output_schema(
    count: int, scope_size: int, language: str | None, difficulty: str | None
):
    properties = {
        "scope_index": {"type": "integer", "minimum": 0, "maximum": scope_size - 1},
        "text": {"type": "string"},
        "options": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 4,
            "maxItems": 4,
        },
        "correct_answer_index": {"type": "integer", "minimum": 0, "maximum": 3},
        "explanation": {"type": "string"},
        "language": {
            "type": "string",
            "enum": [language] if language else ["en", "sq"],
        },
        "difficulty": {
            "type": "string",
            "enum": [difficulty]
            if difficulty in ("easy", "medium", "hard")
            else ["easy", "medium", "hard"],
        },
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "questions": {
                "type": "array",
                "minItems": count,
                "maxItems": count,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": properties,
                    "required": list(properties),
                },
            }
        },
        "required": ["questions"],
    }


def decode_response(raw: str, configuration: dict, count: int):
    value = json.loads(raw)
    if (
        not isinstance(value, dict)
        or set(value) != {"questions"}
        or not isinstance(value["questions"], list)
        or len(value["questions"]) != count
    ):
        raise ValueError("Invalid model question count.")
    questions = []
    allowed = {
        "scope_index",
        "text",
        "options",
        "correct_answer_index",
        "explanation",
        "language",
        "difficulty",
    }
    for item in value["questions"]:
        if not isinstance(item, dict) or set(item) != allowed:
            raise ValueError("Invalid model fields.")
        index = item["scope_index"]
        if type(index) is not int or not 0 <= index < len(configuration["scope"]):
            raise ValueError("Invalid curriculum scope index.")
        scope = configuration["scope"][index]
        questions.append(
            {
                **{k: v for k, v in item.items() if k != "scope_index"},
                "chapter_id": scope["chapter_id"],
                "topic_id": scope["topic_id"],
            }
        )
    return GeneratedBatch.model_validate({"questions": questions}).model_dump_json()
