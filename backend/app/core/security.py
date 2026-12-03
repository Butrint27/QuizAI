import hashlib
import secrets
from datetime import datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings

hasher = PasswordHasher()
# Equalize the missing-user path with an actual password verification.
_dummy_hash = hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, encoded: str | None) -> bool:
    try:
        result = hasher.verify(encoded or _dummy_hash, password)
        return result and encoded is not None
    except (VerificationError, InvalidHashError):
        return False


def csrf_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(
    user_id: UUID, session_id: UUID, settings: Settings, now: datetime
) -> tuple[str, datetime]:
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": str(session_id),
            "iat": now,
            "exp": expires,
            "iss": "quizai",
            "aud": "quizai-web",
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    return token, expires


def decode_token(token: str, settings: Settings) -> tuple[UUID, UUID]:
    claims = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=["HS256"],
        issuer="quizai",
        audience="quizai-web",
        options={"require": ["sub", "jti", "iat", "exp", "iss", "aud"]},
    )
    return UUID(claims["sub"]), UUID(claims["jti"])
