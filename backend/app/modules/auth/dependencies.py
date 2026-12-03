import secrets
from datetime import UTC, datetime
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.dependencies import get_session
from app.core.config import Settings
from app.core.security import csrf_digest, decode_token
from app.modules.users.models import AuthSession, User


def current_user(
    request: Request, session: Annotated[Session, Depends(get_session)]
) -> User:
    token = request.cookies.get("quizai_session")
    if not token:
        raise HTTPException(401, "Please sign in.")
    try:
        user_id, session_id = decode_token(token, Settings())
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(
            401, "Your session expired. Sign in again to resume."
        ) from None
    stored = session.get(AuthSession, session_id)
    user = session.get(User, user_id)
    if (
        stored is None
        or stored.user_id != user_id
        or stored.revoked_at is not None
        or stored.expires_at <= datetime.now(UTC)
        or user is None
        or not user.is_active
    ):
        raise HTTPException(401, "Your session is no longer active.")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        supplied = request.headers.get("X-CSRF-Token", "")
        if not supplied or not secrets.compare_digest(
            csrf_digest(supplied), stored.csrf_hash
        ):
            raise HTTPException(403, "Refresh the page before making changes.")
    request.state.auth_session = stored
    return user


def teacher(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "teacher":
        raise HTTPException(403, "Teacher access is required.")
    return user
