"""One bounded language generation smoke check; never persists a quiz/question."""

import argparse
import json
import time
from pathlib import Path

from sqlalchemy import select

from app.core.config import ROOT, Settings
from app.db.session import transaction
from app.modules.ai.client import OllamaClient, OllamaFailure
from app.modules.ai.models import GenerationJob
from app.modules.ai.validators import validate_batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT.parent / "docs/verification/ollama-albanian-smoke.json",
    )
    parser.add_argument("--model", default=None)
    parser.add_argument("--language", choices=("en", "sq"), default="sq")
    args = parser.parse_args()
    settings = Settings()
    model = args.model or settings.ollama_model
    state = json.loads((ROOT / ".env.workflow").read_text())
    with transaction() as session:
        job = session.scalar(
            select(GenerationJob).where(GenerationJob.id == state["job_id"])
        )
        config = {
            **job.configuration,
            "count": 1,
            "language": "Albanian" if args.language == "sq" else "English",
            "language_code": args.language,
            "model": model,
            "question_style": "a direct factual identification question",
        }
    client = OllamaClient(settings)
    start = time.monotonic()
    report = {
        "model": model,
        "language": args.language,
        "database_writes": False,
    }
    try:
        client.warm_up(model)
        raw = client.generate(config, 1, [])
        batch = validate_batch(
            raw, 1, config["scope"], set(), args.language, config["difficulty"]
        )
        report.update(
            status="passed_structural_validation",
            question=batch.questions[0].model_dump(mode="json"),
        )
        print(
            "PASS: one real language-declared structured question. Language/content review remains required.",
            flush=True,
        )
    except (OllamaFailure, ValueError):
        report.update(status="failed")
        print(
            "FAIL: language smoke check. No question was substituted or persisted.",
            flush=True,
        )
    finally:
        client.close()
        report["wall_seconds"] = round(time.monotonic() - start, 3)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0 if report["status"] == "passed_structural_validation" else 1


if __name__ == "__main__":
    raise SystemExit(main())
