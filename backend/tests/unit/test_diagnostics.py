from unittest.mock import MagicMock, patch

import httpx
import pytest
from sqlalchemy.exc import OperationalError

from app.db.diagnostics import DatabaseReport, check_database
from app.modules.ai.service import check_ai
from scripts.check_connections import main, run_checks


def test_database_ready():
    connection = MagicMock()
    connection.scalar.side_effect = ["quizai", 1]
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    with (
        patch("app.db.diagnostics.MigrationContext") as context,
        patch("app.db.diagnostics.verify_schema", return_value=True),
        patch("app.db.diagnostics.expected_revision", return_value="head"),
    ):
        context.configure.return_value.get_current_revision.return_value = "head"
        report = check_database(engine)
    assert report.ready


@pytest.mark.parametrize("revision,schema", [("old", True), ("head", False)])
def test_schema_or_revision_mismatch(revision, schema):
    connection = MagicMock()
    connection.scalar.side_effect = ["quizai", 1]
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    with (
        patch("app.db.diagnostics.MigrationContext") as context,
        patch("app.db.diagnostics.verify_schema", return_value=schema),
        patch("app.db.diagnostics.expected_revision", return_value="head"),
    ):
        context.configure.return_value.get_current_revision.return_value = revision
        report = check_database(engine)
    assert not report.ready
    assert report.error == "schema_or_revision_mismatch"


@pytest.mark.parametrize(
    "sqlstate,expected",
    [
        ("28P01", "authentication_failed"),
        ("08001", "database_unavailable"),
        (None, "database_unavailable"),
    ],
)
def test_safe_connection_failures(sqlstate, expected):
    error = Exception("sensitive-driver-message")
    error.sqlstate = sqlstate
    engine = MagicMock()
    engine.connect.side_effect = OperationalError("private-url", {}, error)
    report = check_database(engine)
    assert not report.ready
    assert report.error == expected
    assert "sensitive" not in str(report.to_dict())
    assert "private" not in str(report.to_dict())


@pytest.mark.parametrize("models,available", [(["qwen3.5:2b"], True), ([], False)])
def test_ai_model_presence(settings, models, available):
    response = httpx.Response(
        200,
        json={"models": [{"name": name} for name in models]},
        request=httpx.Request("GET", "http://localhost"),
    )
    with patch("app.modules.ai.service.httpx.Client") as client:
        client.return_value.__enter__.return_value.get.return_value = response
        assert check_ai(settings)["model_available"] is available


def test_ai_connection_failure(settings):
    with patch("app.modules.ai.service.httpx.Client") as client:
        client.return_value.__enter__.return_value.get.side_effect = httpx.ConnectError(
            "private"
        )
        assert check_ai(settings) == {
            "ollama": "unavailable",
            "model": "qwen3.5:2b",
            "model_available": False,
        }


def test_diagnostic_failure_exit_and_redaction(settings, capsys):
    with (
        patch("scripts.check_connections.Settings", return_value=settings),
        patch("scripts.check_connections.build_engine") as engine,
        patch(
            "scripts.check_connections.check_database",
            return_value=DatabaseReport(error="authentication_failed"),
        ),
        patch(
            "scripts.check_connections.check_ai",
            return_value={"ollama": "available", "model_available": True},
        ),
    ):
        assert main() == 1
        engine.return_value.dispose.assert_called_once()
    assert "FAIL" in capsys.readouterr().out


def test_diagnostics_success(settings):
    report = DatabaseReport(True, True, True, True, True, True)
    with (
        patch("scripts.check_connections.build_engine"),
        patch("scripts.check_connections.check_database", return_value=report),
        patch(
            "scripts.check_connections.check_ai",
            return_value={"ollama": "available", "model_available": True},
        ),
    ):
        assert all(passed for _, passed in run_checks(settings))
