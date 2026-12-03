"""Read-only diagnostics. Never return raw driver exceptions or configuration."""

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.migrations import expected_revision

TRIGGERS = {
    "guard_quiz_publication",
    "guard_questions",
    "guard_options",
    "guard_topics",
    "guard_student_answers",
}


@dataclass
class DatabaseReport:
    connectivity: bool = False
    authentication: bool = False
    identity: bool = False
    query: bool = False
    revision: bool = False
    schema: bool = False
    current_revision: str | None = None
    error: str | None = None

    @property
    def ready(self) -> bool:
        return all(
            (
                self.connectivity,
                self.authentication,
                self.identity,
                self.query,
                self.revision,
                self.schema,
            )
        )

    def to_dict(self) -> dict:
        return asdict(self)


def verify_schema(connection) -> bool:
    inspector = inspect(connection)
    if not set(Base.metadata.tables).issubset(inspector.get_table_names()):
        return False
    # Alembic compares columns/types/defaults/nullability/FKs/indexes/uniques.
    context = MigrationContext.configure(
        connection, opts={"compare_type": True, "compare_server_default": True}
    )
    if compare_metadata(context, Base.metadata):
        return False
    # Autogeneration does not compare CHECK constraints or primary keys reliably.
    for table in Base.metadata.sorted_tables:
        pk = inspector.get_pk_constraint(table.name)
        if pk["constrained_columns"] != [
            column.name for column in table.primary_key.columns
        ]:
            return False
        checks = {item["name"] for item in inspector.get_check_constraints(table.name)}
        expected = {
            str(item.name)
            for item in table.constraints
            if item.__class__.__name__ == "CheckConstraint"
        }
        if checks != expected:
            return False
    try:
        manifest = json.loads(
            Path(__file__).with_name("schema_integrity.json").read_text()
        )
    except (OSError, ValueError):
        return False
    for table in Base.metadata.sorted_tables:
        if sorted(
            inspector.get_check_constraints(table.name), key=lambda item: item["name"]
        ) != manifest["checks"].get(table.name, []):
            return False
    functions = {
        name: hashlib.sha256(definition.encode()).hexdigest()
        for name, definition in connection.execute(
            text(
                "SELECT proname, pg_get_functiondef(oid) FROM pg_proc WHERE pronamespace='public'::regnamespace AND proname LIKE 'quizai_guard_%'"
            )
        )
    }
    if functions != manifest["functions"]:
        return False
    triggers = {
        name: definition
        for name, definition in connection.execute(
            text(
                "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal AND tgenabled <> 'D' AND tgname LIKE 'guard_%' AND tgrelid IN (SELECT oid FROM pg_class WHERE relnamespace='public'::regnamespace)"
            )
        )
    }
    return triggers == manifest["triggers"]


def check_database(engine: Engine, deep: bool = True) -> DatabaseReport:
    report = DatabaseReport()
    try:
        with engine.connect() as connection:
            report.connectivity = True
            report.authentication = True
            report.identity = (
                connection.scalar(text("SELECT current_database()")) == "quizai"
            )
            report.query = connection.scalar(text("SELECT 1")) == 1
            if not report.identity:
                report.error = "wrong_database"
                return report
            report.current_revision = MigrationContext.configure(
                connection
            ).get_current_revision()
            report.revision = report.current_revision == expected_revision()
            report.schema = (
                verify_schema(connection)
                if deep
                else set(Base.metadata.tables).issubset(
                    inspect(connection).get_table_names()
                )
            )
            if not report.revision or not report.schema:
                report.error = "schema_or_revision_mismatch"
    except SQLAlchemyError as exc:
        # Classify using SQLSTATE, never driver text (which may contain secrets).
        state = getattr(getattr(exc, "orig", None), "sqlstate", None)
        report.error = (
            "authentication_failed"
            if state in ("28P01", "28000")
            else "database_unavailable"
        )
    return report
