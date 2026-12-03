"""Opt-in read-only smoke checks; no fixtures insert or remove academic data."""

import os

import pytest

from app.core.config import Settings
from app.db.diagnostics import check_database
from app.db.session import build_engine
from app.modules.ai.service import check_ai

pytestmark = pytest.mark.skipif(
    os.getenv("QUIZAI_LIVE_CHECKS") != "1", reason="Opt in with QUIZAI_LIVE_CHECKS=1"
)


def test_postgresql_schema_readonly():
    engine = build_engine(Settings())
    try:
        assert check_database(engine).ready
    finally:
        engine.dispose()


def test_ollama_model_available():
    report = check_ai(Settings())
    assert report["ollama"] == "available"
    assert report["model_available"]


def test_authorized_result_query_shapes_readonly():
    """Execute result SELECTs with nonexistent identities; persist no test user."""
    from uuid import uuid4

    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.modules.results.router import Filters, list_results, summary
    from app.modules.users.models import User

    engine = build_engine(Settings())
    try:
        with Session(engine) as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            for role in ("teacher", "student"):
                user = User(id=uuid4(), role=role)
                assert list_results(session, user, Filters(), "date", 0, 100) == []
                result = summary(session, user, Filters())
                assert result["assessments"] == 0
                assert str(result["earned_points"]) == "0"
            session.rollback()
    finally:
        engine.dispose()
