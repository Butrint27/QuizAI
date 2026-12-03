"""Create private local configuration without replacing existing values."""

import os
import secrets
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def initialize(path: Path = ROOT / ".env") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    values = dict(dotenv_values(path, interpolate=False)) if path.exists() else {}
    secret = values.get("JWT_SECRET_KEY") or ""
    if len(secret) < 64 or secret.lower().startswith(("change", "placeholder")):
        values["JWT_SECRET_KEY"] = secrets.token_urlsafe(64)
    defaults = {
        "APP_NAME": "QuizAI",
        "APP_HOST": "127.0.0.1",
        "APP_PORT": "8000",
        "OLLAMA_CONNECT_TIMEOUT_SECONDS": "5",
        "OLLAMA_LOAD_TIMEOUT_SECONDS": "180",
        "OLLAMA_CONTEXT_SIZE": "2048",
        "OLLAMA_OUTPUT_TOKEN_LIMIT": "1024",
        "OLLAMA_BATCH_SIZE": "1",
        "OLLAMA_RETRY_LIMIT": "3",
        "OLLAMA_NUM_THREADS": "2",
        "OLLAMA_KEEP_ALIVE_SECONDS": "120",
        "OLLAMA_THINK": "false",
        "APP_ENV": "development",
        "OLLAMA_BASE_URL": "http://localhost:11434",
        "OLLAMA_MODEL": "qwen3.5:2b",
        "OLLAMA_TIMEOUT_SECONDS": "180",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
        "SCHOOL_TIMEZONE": "Europe/Belgrade",
        "CORS_ORIGINS": '["http://localhost:5173"]',
    }
    for key, value in defaults.items():
        values.setdefault(key, value)
    # Create a private temporary file and replace atomically, preserving values.
    temporary = path.with_name(path.name + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w") as stream:
            for key, value in values.items():
                escaped = str(value or "").replace("\\", "\\\\").replace("'", "\\'")
                stream.write(f"{key}='{escaped}'\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def initialize_database(settings=None) -> None:
    from sqlalchemy import inspect, text
    from sqlalchemy.exc import SQLAlchemyError

    from alembic import command
    from app.core.config import Settings
    from app.core.exceptions import DatabaseUnavailable, SchemaMismatch
    from app.db.base import Base
    from app.db.diagnostics import check_database
    from app.db.migrations import migration_config
    from app.db.session import build_engine

    settings = settings or Settings()
    engine = build_engine(settings)
    try:
        # One transaction owns preflight, migration and verification. A failed
        # migration rolls back; concurrent initialization serializes here.
        with engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(71027)"))
            if connection.scalar(text("SELECT current_database()")) != "quizai":
                raise DatabaseUnavailable(
                    "Initialization requires the existing quizai database."
                )
            tables = set(inspect(connection).get_table_names(schema="public"))
            if tables - set(Base.metadata.tables) - {"alembic_version"}:
                raise SchemaMismatch(
                    "Unexpected public tables exist. Inspect the database before migrating."
                )
            if tables and "alembic_version" not in tables:
                raise SchemaMismatch(
                    "Unversioned existing tables found. No migration applied."
                )
            config = migration_config()
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            # Verify on the same connection before committing migration changes.
            from alembic.migration import MigrationContext

            from app.db.diagnostics import verify_schema
            from app.db.migrations import expected_revision

            if MigrationContext.configure(
                connection
            ).get_current_revision() != expected_revision() or not verify_schema(
                connection
            ):
                raise SchemaMismatch(
                    "Schema verification failed; migration transaction rolled back."
                )
        if not check_database(engine).ready:
            raise SchemaMismatch("Post-migration readiness verification failed.")
    except SQLAlchemyError:
        raise DatabaseUnavailable(
            "PostgreSQL connection or migration failed. Verify private configuration and service availability."
        ) from None
    finally:
        engine.dispose()


def main() -> int:
    from pydantic import ValidationError

    from app.core.exceptions import DatabaseUnavailable, SchemaMismatch

    try:
        initialize()
        initialize_database()
    except (DatabaseUnavailable, SchemaMismatch) as exc:
        print(f"Initialization failed: {exc}")
        return 1
    except (ValidationError, OSError):
        print(
            "Initialization failed: invalid configuration or inaccessible configuration file. Secrets withheld."
        )
        return 1
    print(
        "Configuration preserved; quizai migrations and schema verified. Secrets withheld."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
