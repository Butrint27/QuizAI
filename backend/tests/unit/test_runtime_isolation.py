from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.dependencies import get_session
from app.main import app
from app.modules.users.models import User


def test_authentication_and_registration_classes_do_not_require_ai():
    session = MagicMock()
    user = User(
        id=uuid4(),
        first_name="Test",
        last_name="Teacher",
        email="unit@example.com",
        role="teacher",
        is_active=True,
        password_hash="not-used",
    )

    def override():
        yield session

    app.dependency_overrides[get_session] = override
    try:
        with (
            patch(
                "app.main.check_ai",
                side_effect=AssertionError("AI must not be contacted"),
            ),
            patch(
                "app.modules.ai.client.OllamaClient.generate",
                side_effect=AssertionError("AI unavailable"),
            ) as generate,
            patch("app.modules.auth.service.find_by_email", return_value=user),
            patch("app.modules.auth.service.verify_password", return_value=True),
            TestClient(app) as client,
        ):
            assert client.get("/auth/classes").status_code == 404
            assert client.get("/api/v1/auth/classes").status_code == 200
            result = client.post(
                "/api/v1/auth/login",
                headers={"Origin": "http://localhost:5173"},
                json={"email": "unit@example.com", "password": "unit-password"},
            )
            assert result.status_code == 200
            assert "HttpOnly" in result.headers.get_list("set-cookie")[0]
            generate.assert_not_called()
    finally:
        app.dependency_overrides.pop(get_session, None)
