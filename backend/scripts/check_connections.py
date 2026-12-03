"""Safe, read-only checks against the one persistent application database."""

from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import DatabaseUnavailable
from app.db.diagnostics import check_database
from app.db.session import build_engine
from app.modules.ai.service import check_ai


def run_checks(settings: Settings) -> list[tuple[str, bool]]:
    checks = [("Application configuration", True), ("JWT signing configuration", True)]
    try:
        engine = build_engine(settings)
        try:
            report = check_database(engine)
        finally:
            engine.dispose()
        checks.extend(
            [
                ("PostgreSQL connectivity", report.connectivity),
                ("PostgreSQL authentication", report.authentication),
                ("quizai database identity", report.identity),
                ("SELECT 1 query", report.query),
                ("Alembic migration revision", report.revision),
                ("Database schema verification", report.schema),
            ]
        )
        if report.error:
            checks.append((f"Database status: {report.error}", False))
    except DatabaseUnavailable:
        checks.append(("DATABASE_URL configured", False))
    ai = check_ai(settings)
    checks.extend(
        [
            ("Ollama connectivity", ai["ollama"] == "available"),
            ("Configured Ollama model", ai["model_available"]),
        ]
    )
    return checks


def main() -> int:
    print("QuizAI Connection Diagnostics")
    try:
        checks = run_checks(Settings())
    except ValidationError:
        print("[FAIL] Application configuration is invalid; secrets withheld.")
        return 1
    for label, passed in checks:
        print(f"[{'PASS' if passed else 'FAIL'}] {label}")
    return 0 if all(passed for _, passed in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
