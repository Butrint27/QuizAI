import secrets
from datetime import UTC, datetime
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import csrf_digest, decode_token
from app.db.session import get_session
from app.modules.auth.models import AuthSession, User

DB = Annotated[Session, Depends(get_session, scope="function")]


def current_user(request: Request, db: DB):
    token = request.cookies.get("quizai_session")
    if not token:
        raise HTTPException(401, "Please sign in.")
    try:
        user_id, session_id = decode_token(token, Settings())
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, "Your session expired. Sign in again.") from None
    stored = db.get(AuthSession, session_id)
    user = db.get(User, user_id)
    if (
        stored is None
        or user is None
        or stored.user_id != user.id
        or not user.is_active
        or stored.revoked_at is not None
        or stored.expires_at <= datetime.now(UTC)
    ):
        raise HTTPException(401, "Your session is no longer active.")
    if request.method not in ("GET", "HEAD", "OPTIONS") and not secrets.compare_digest(
        csrf_digest(request.headers.get("X-CSRF-Token", "")), stored.csrf_hash
    ):
        raise HTTPException(403, "Refresh before making changes.")
    request.state.auth_session = stored
    return user


Authenticated = Annotated[User, Depends(current_user)]


def teacher(user: Authenticated):
    if user.role != "teacher":
        raise HTTPException(403, "Teacher access is required.")
    return user


def student(user: Authenticated):
    if user.role != "student":
        raise HTTPException(403, "Student access is required.")
    return user


Teacher = Annotated[User, Depends(teacher)]
Student = Annotated[User, Depends(student)]


def require_record(db, model, identifier):
    record = db.get(model, identifier)
    if record is None:
        raise HTTPException(404, "Record not found.")
    return record
