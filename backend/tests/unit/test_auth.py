from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request

from app.core.security import (
    csrf_digest,
    decode_token,
    hash_password,
    issue_token,
    verify_password,
)
from app.main import app
from app.modules.auth.dependencies import current_user, teacher
from app.modules.auth.schemas import RegisterInput
from app.modules.auth.service import register
from app.modules.users.models import AuthSession, User


def test_argon2_and_invalid_password():
    encoded = hash_password("Long secure passphrase!")
    assert encoded.startswith("$argon2id$")
    assert verify_password("Long secure passphrase!", encoded)
    assert not verify_password("incorrect", encoded)
    assert not verify_password("anything", None)
    assert not verify_password("anything", "invalid-hash")


def test_jwt_expiration_and_signature(settings):
    user_id, session_id = uuid4(), uuid4()
    token, _ = issue_token(user_id, session_id, settings, datetime.now(UTC))
    assert decode_token(token, settings) == (user_id, session_id)
    expired, _ = issue_token(
        user_id, session_id, settings, datetime.now(UTC) - timedelta(hours=2)
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(expired, settings)
    settings.jwt_secret_key = type(settings.jwt_secret_key)("z" * 86)
    with pytest.raises(jwt.InvalidSignatureError):
        decode_token(token, settings)


@pytest.mark.parametrize(
    "overrides",
    [
        {"role": "teacher"},
        {"email": "student@other.com"},
        {"password_confirmation": "wrong"},
        {"first_name": "   "},
    ],
)
def test_registration_validation(overrides):
    payload = {
        "first_name": "Ada",
        "last_name": "L",
        "email": "student@gmail.com",
        "password": "valid-password-123",
        "password_confirmation": "valid-password-123",
        "class_id": uuid4(),
    }
    payload.update(overrides)
    with pytest.raises(ValidationError):
        RegisterInput(**payload)


def test_invalid_class_cannot_register():
    payload = RegisterInput(
        first_name="Ada",
        last_name="L",
        email="student@gmail.com",
        password="valid-password-123",
        password_confirmation="valid-password-123",
        class_id=uuid4(),
    )
    session = MagicMock()
    session.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        register(session, payload)
    assert error.value.status_code == 422
    session.add.assert_not_called()


def test_student_cannot_be_teacher():
    with pytest.raises(HTTPException) as error:
        teacher(User(role="student"))
    assert error.value.status_code == 403


@pytest.mark.parametrize(
    "revoked,csrf,method,expected",
    [
        (False, "correct", "POST", True),
        (False, "wrong", "POST", False),
        (True, "correct", "GET", False),
    ],
)
def test_session_revocation_and_csrf(settings, revoked, csrf, method, expected):
    uid, sid = uuid4(), uuid4()
    user = User(id=uid, role="student", is_active=True)
    stored = AuthSession(
        id=sid,
        user_id=uid,
        csrf_hash=csrf_digest("correct"),
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
        revoked_at=datetime.now(UTC) if revoked else None,
    )
    token, _ = issue_token(uid, sid, settings, datetime.now(UTC))
    request = Request(
        {
            "type": "http",
            "method": method,
            "headers": [
                (b"cookie", f"quizai_session={token}".encode()),
                (b"x-csrf-token", csrf.encode()),
            ],
        }
    )
    session = MagicMock()
    session.get.side_effect = [stored, user]
    with patch("app.modules.auth.dependencies.Settings", return_value=settings):
        if expected:
            assert current_user(request, session) is user
        else:
            with pytest.raises(HTTPException):
                current_user(request, session)


def test_origin_guard_and_password_redaction():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login", json={"email": "bad", "password": "password-sentinel"}
        )
        assert response.status_code == 403
        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "bad", "password": "password-sentinel"},
        )
        assert response.status_code == 422
        assert "password-sentinel" not in response.text
