import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import ValidationError

from app.modules.ai.worker import Generated, Interrupted, request


def test_structured_output_rejects_missing_explanation_and_unstable_keys():
    with pytest.raises(ValidationError):
        Generated.model_validate(
            {
                "text": "Question",
                "options": [{"id": "1", "text": "A"}] * 4,
                "correct_option": "1",
            }
        )


def test_cancel_closes_pending_http_request(monkeypatch):
    from app.modules.ai import worker

    monkeypatch.setattr(worker, "checkpoint", lambda identifier: False)

    async def inline(function, *args):
        return function(*args)

    monkeypatch.setattr(worker.asyncio, "to_thread", inline)

    async def run():
        client = AsyncMock()

        async def hanging(*args, **kwargs):
            await asyncio.sleep(30)

        client.post.side_effect = hanging
        with pytest.raises(Interrupted):
            await request(client, "fictional-job", {})

    asyncio.run(run())


def test_real_http_client_timeout_propagates():
    async def handler(_request):
        raise httpx.ReadTimeout("Controlled unit timeout")

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://ollama.invalid"
        ) as client:
            with pytest.raises(httpx.ReadTimeout):
                await request(client, "fictional-job", {})

    asyncio.run(run())


def test_cancel_retry_fences_old_run_even_if_same_job_is_queued_again():
    from types import SimpleNamespace
    from uuid import uuid4

    from app.modules.ai.worker import Run, current_run

    row = SimpleNamespace(status="generating", attempts=1)
    old = Run(uuid4(), 1)
    assert current_run(row, old)
    row.status = "cancelled"
    assert not current_run(row, old)
    row.status = "queued"
    assert not current_run(row, old)
    row.status = "loading"
    row.attempts = 2
    assert not current_run(row, old) and current_run(row, Run(old.id, 2))
