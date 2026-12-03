import json
from copy import deepcopy
from unittest.mock import MagicMock, patch
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.ai.batches import BatchFailure, GenerationInterrupted, generate_batches
from app.modules.ai.client import OllamaClient, OllamaFailure


def config(count=5):
    return {
        "count": count,
        "subject": "History",
        "grade_level": 10,
        "difficulty": "easy",
        "language": "English",
        "language_code": "en",
        "scope": [
            {
                "chapter_id": str(uuid4()),
                "topic_id": None,
                "chapter_title": "World War I",
                "topic_title": None,
            }
        ],
    }


def response(configuration, index, count):
    return json.dumps(
        {
            "questions": [
                {
                    "chapter_id": configuration["scope"][0]["chapter_id"],
                    "topic_id": None,
                    "language": "en",
                    "text": f"History question {n}?",
                    "explanation": "Explanation",
                    "difficulty": "easy",
                    "options": ["A", "B", "C", "D"],
                    "correct_answer_index": 0,
                }
                for n in range(index, index + count)
            ]
        }
    )


def test_configurable_batches_preserve_partial_failure_and_resume(settings):
    settings.ollama_batch_size = 2
    configuration = config()
    checkpoints = []
    persist = lambda value: checkpoints.append(deepcopy(value)) or True
    client = MagicMock()
    client.generate.side_effect = [
        response(configuration, 1, 2),
        "invalid",
        "invalid",
        "invalid",
    ]
    with pytest.raises(BatchFailure):
        generate_batches(client, configuration, settings, persist)
    assert client.generate.call_count == 4
    assert len(checkpoints[-1]["questions"]) == 2
    assert checkpoints[-1]["batch_attempts"] == 3
    retry = {**checkpoints[-1], "batch_attempts": 0}
    client.reset_mock()
    client.generate.side_effect = [
        response(configuration, 3, 2),
        response(configuration, 5, 1),
    ]
    result = generate_batches(client, configuration, settings, persist, progress=retry)
    assert [q.text for q in result] == [f"History question {n}?" for n in range(1, 6)]
    assert [call.args[1] for call in client.generate.call_args_list] == [2, 1]


def test_duplicate_across_saved_batches_is_rejected(settings):
    configuration = config(2)
    client = MagicMock()
    client.generate.return_value = response(configuration, 1, 1)
    snapshots = []
    with pytest.raises(BatchFailure):
        generate_batches(
            client,
            configuration,
            settings,
            lambda p: snapshots.append(deepcopy(p)) or True,
        )
    assert len(snapshots[-1]["questions"]) == 1
    assert snapshots[-1]["last_error"] == "model_output_validation_failed"


def test_revision_change_interrupts_before_inference(settings):
    client = MagicMock()
    with pytest.raises(GenerationInterrupted):
        generate_batches(client, config(), settings, lambda p: False)
    client.generate.assert_not_called()


@pytest.mark.parametrize("changed", [{"language": "sq"}, {"difficulty": "hard"}])
def test_batch_enforces_declared_language_and_requested_difficulty(settings, changed):
    configuration = config(1)
    question = json.loads(response(configuration, 1, 1))["questions"][0]
    question.update(changed)
    client = MagicMock()
    client.generate.return_value = json.dumps({"questions": [question]})
    with pytest.raises(BatchFailure):
        generate_batches(client, configuration, settings, lambda p: True)
    assert client.generate.call_count == settings.ollama_retry_limit


def test_unknown_upstream_error_never_persists_secrets(settings):
    client = MagicMock()
    client.generate.side_effect = OllamaFailure("credential-sentinel")
    snapshots = []
    with pytest.raises(BatchFailure) as error:
        generate_batches(
            client, config(1), settings, lambda p: snapshots.append(p) or True
        )
    assert "credential-sentinel" not in str(error.value)
    assert "credential-sentinel" not in json.dumps(snapshots)


@pytest.mark.parametrize("thinking", [True, False])
def test_model_specific_options_and_configured_model(settings, thinking):
    settings.ollama_model = "configured-local-model"
    settings.ollama_context_size = 4096
    settings.ollama_output_token_limit = 768
    client = OllamaClient(settings)
    show = httpx.Response(
        200,
        json={
            "capabilities": ["completion", "thinking"] if thinking else ["completion"]
        },
        request=httpx.Request("POST", "http://localhost/api/show"),
    )
    generated = httpx.Response(
        200,
        json={
            "done": True,
            "done_reason": "stop",
            "response": json.dumps(
                {
                    "questions": [
                        {
                            "scope_index": 0,
                            "text": "History question?",
                            "explanation": "Explanation",
                            "language": "en",
                            "difficulty": "easy",
                            "options": ["A", "B", "C", "D"],
                            "correct_answer_index": 0,
                        }
                    ]
                }
            ),
        },
        request=httpx.Request("POST", "http://localhost/api/generate"),
    )
    try:
        with patch.object(client.client, "post", side_effect=[show, generated]) as post:
            assert len(json.loads(client.generate(config(1), 1, []))["questions"]) == 1
            payload = post.call_args.kwargs["json"]
        assert payload["model"] == "configured-local-model"
        assert payload["options"]["num_ctx"] == 4096
        assert payload["options"]["num_predict"] == 768
        assert ("think" in payload) is thinking
        if thinking:
            assert payload["think"] is False
    finally:
        client.close()


def test_invalid_or_truncated_completion_is_not_accepted(settings):
    client = OllamaClient(settings)
    client.capabilities[settings.ollama_model] = {"completion"}
    response_object = httpx.Response(
        200,
        json={"done": True, "done_reason": "length", "response": '{"questions":[]}'},
        request=httpx.Request("POST", "http://localhost/api/generate"),
    )
    try:
        with (
            patch.object(client.client, "post", return_value=response_object),
            pytest.raises(OllamaFailure, match="incomplete_model_response"),
        ):
            client.generate(config(1), 1, [])
    finally:
        client.close()


def test_port_and_default_model_configuration():
    settings = Settings(_env_file=None, jwt_secret_key="s" * 86)
    assert settings.app_port == 8000
    assert settings.ollama_model == "qwen3.5:2b"
    assert settings.ollama_batch_size == 1
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key="s" * 86, ollama_retry_limit=4)


def test_cold_loading_has_separate_bounded_budget(settings):
    client = OllamaClient(settings)
    empty = httpx.Response(
        200,
        json={"models": []},
        request=httpx.Request("GET", "http://localhost/api/ps"),
    )
    loaded = httpx.Response(
        200,
        json={"done": True, "done_reason": "load"},
        request=httpx.Request("POST", "http://localhost/api/generate"),
    )
    try:
        with (
            patch.object(client.client, "get", return_value=empty),
            patch.object(client.client, "post", return_value=loaded) as post,
        ):
            client.warm_up("configured-model")
        args = post.call_args.kwargs
        assert args["timeout"].read == settings.ollama_load_timeout_seconds
        assert "prompt" not in args["json"]
        assert args["json"]["model"] == "configured-model"
    finally:
        client.close()


def test_loaded_model_skips_cold_load(settings):
    client = OllamaClient(settings)
    loaded = httpx.Response(
        200,
        json={
            "models": [
                {
                    "name": "configured-model",
                    "context_length": settings.ollama_context_size,
                }
            ]
        },
        request=httpx.Request("GET", "http://localhost/api/ps"),
    )
    try:
        with (
            patch.object(client.client, "get", return_value=loaded),
            patch.object(client.client, "post") as post,
        ):
            client.warm_up("configured-model")
        post.assert_not_called()
    finally:
        client.close()


def test_wire_scope_is_mapped_by_server_not_generated_identifiers():
    from app.modules.ai.wire import decode_response, output_schema

    configuration = config(1)
    wire = {
        "questions": [
            {
                "scope_index": 0,
                "text": "History question?",
                "explanation": "Explanation",
                "language": "en",
                "difficulty": "easy",
                "options": ["A", "B", "C", "D"],
                "correct_answer_index": 0,
            }
        ]
    }
    result = json.loads(decode_response(json.dumps(wire), configuration, 1))
    assert (
        result["questions"][0]["chapter_id"] == configuration["scope"][0]["chapter_id"]
    )
    schema = output_schema(1, 1, "en", "easy")
    assert schema["properties"]["questions"]["maxItems"] == 1
    wire["questions"][0]["scope_index"] = 2
    with pytest.raises(ValueError):
        decode_response(json.dumps(wire), configuration, 1)


def test_option_display_labels_cannot_hide_duplicate_answers():
    from app.modules.quizzes.schemas import QuestionInput

    with pytest.raises(ValidationError):
        QuestionInput(
            text="Which year?",
            explanation="An explanation",
            difficulty="easy",
            options=["A) 1914", "B) 1914", "C) 1918", "D) 1939"],
            correct_answer_index=0,
        )


def test_fully_saved_checkpoint_can_finish_without_ai(settings):
    configuration = config(1)
    question = json.loads(response(configuration, 1, 1))["questions"][0]
    configuration["progress"] = {"questions": [question], "batch_attempts": 0}
    client = MagicMock()
    result = generate_batches(
        client,
        configuration,
        settings,
        lambda p: True,
        progress=configuration["progress"],
    )
    assert len(result) == 1
    client.generate.assert_not_called()


def test_english_text_cannot_pass_albanian_request_with_false_language_label():
    from app.modules.ai.validators import validate_batch

    configuration = config(1)
    question = json.loads(response(configuration, 1, 1))["questions"][0]
    question.update(text="Which event began the conflict?", language="sq")
    with pytest.raises(ValueError, match="language"):
        validate_batch(
            json.dumps({"questions": [question]}),
            1,
            configuration["scope"],
            set(),
            "sq",
            "easy",
        )


def test_albanian_request_uses_localized_system_instructions():
    from app.modules.ai.prompts import system_prompt

    assert "gjuhën shqipe" in system_prompt({"language_code": "sq"})
    assert "high-school" in system_prompt({"language_code": "en"})


@pytest.mark.parametrize("payload", [None, [], {"done": True, "response": None}])
def test_malformed_completion_envelopes_fail_safely(settings, payload):
    client = OllamaClient(settings)
    client.capabilities[settings.ollama_model] = {"completion"}
    result = httpx.Response(
        200,
        json=payload,
        request=httpx.Request("POST", "http://localhost/api/generate"),
    )
    try:
        with (
            patch.object(client.client, "post", return_value=result),
            pytest.raises(OllamaFailure),
        ):
            client.generate(config(1), 1, [])
    finally:
        client.close()
