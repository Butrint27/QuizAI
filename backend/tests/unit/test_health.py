from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.db.diagnostics import DatabaseReport
from app.main import app


def test_liveness_without_database():
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"


@pytest.mark.parametrize(
    "report,code",
    [
        (DatabaseReport(True, True, True, True, True, True), 200),
        (DatabaseReport(), 503),
        (DatabaseReport(True, True, True, True, False, True), 503),
    ],
)
def test_readiness_is_independent_of_ollama(report, code):
    with (
        patch("app.main.get_engine"),
        patch("app.main.check_database", return_value=report),
        patch(
            "app.main.check_ai",
            side_effect=AssertionError("Readiness must not call AI"),
        ),
        TestClient(app) as client,
    ):
        response = client.get("/health/ready")
    assert response.status_code == code
    assert set(response.json()) == {"status"}
