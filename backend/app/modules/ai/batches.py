"""Pure orchestration with a durable-checkpoint boundary; no database dependencies."""

import json

from app.modules.ai.client import OllamaFailure
from app.modules.ai.schemas import GeneratedQuestion
from app.modules.ai.validators import normalized, validate_batch


class GenerationInterrupted(RuntimeError):
    pass


class BatchFailure(RuntimeError):
    pass


def generate_batches(
    client, configuration, settings, checkpoint, existing=None, progress=None
):
    existing = existing or []
    progress = progress or {"questions": [], "batch_attempts": 0}
    saved = [GeneratedQuestion.model_validate(q) for q in progress.get("questions", [])]
    requested = configuration["count"]
    if len(saved) > requested:
        raise BatchFailure("invalid_saved_progress")
    # Revalidate saved batches against the current immutable generation scope.
    for index in range(0, len(saved), 10):
        prior = existing + [q.text for q in saved[:index]]
        batch = saved[index : index + 10]
        validate_batch(
            json.dumps({"questions": [q.model_dump(mode="json") for q in batch]}),
            len(batch),
            configuration["scope"],
            {normalized(t) for t in prior},
            configuration.get("language_code"),
            configuration.get("difficulty"),
        )
    while len(saved) < requested:
        attempts = progress.get("batch_attempts", 0)
        count = min(settings.ollama_batch_size, requested - len(saved))
        failure = "generation_or_validation_failed"
        while attempts < settings.ollama_retry_limit:
            attempts += 1
            progress = {
                **progress,
                "questions": [q.model_dump(mode="json") for q in saved],
                "batch_attempts": attempts,
            }
            if not checkpoint(progress):
                raise GenerationInterrupted("Generation ownership or revision changed.")
            try:
                previous = existing + [q.text for q in saved]
                styles = (
                    "a direct definition question",
                    "a question identifying members of a group or category",
                    "a chronology or sequence question",
                    "a comparison question",
                )
                request_configuration = {
                    **configuration,
                    "question_style": styles[
                        (len(saved) + len(existing) + attempts - 1) % len(styles)
                    ],
                }
                raw = client.generate(request_configuration, count, previous)
                batch = validate_batch(
                    raw,
                    count,
                    configuration["scope"],
                    {normalized(t) for t in previous},
                    configuration.get("language_code"),
                    configuration.get("difficulty"),
                )
                saved.extend(batch.questions)
                progress = {
                    "questions": [q.model_dump(mode="json") for q in saved],
                    "batch_attempts": 0,
                }
                if not checkpoint(progress):
                    raise GenerationInterrupted(
                        "Generation ownership or revision changed."
                    )
                break
            except OllamaFailure as error:
                allowed = {
                    "ollama_timeout",
                    "model_unavailable",
                    "ollama_http_failure",
                    "incomplete_model_response",
                    "invalid_or_unavailable_model_response",
                }
                failure = (
                    str(error) if str(error) in allowed else "ollama_request_failed"
                )
            except ValueError as error:
                failure = "model_output_validation_failed"
                description = str(error).lower()
                progress["validation_issue"] = next(
                    (
                        key
                        for key in (
                            "duplicate",
                            "scope",
                            "difficulty",
                            "language",
                            "options",
                            "count",
                        )
                        if key in description
                    ),
                    "schema",
                )
            progress = {**progress, "last_error": failure}
            if not checkpoint(progress):
                raise GenerationInterrupted("Generation ownership or revision changed.")
        else:
            raise BatchFailure(failure)
    return saved
