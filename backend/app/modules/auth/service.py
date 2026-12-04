import secrets
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import csrf_digest, hash_password, issue_token, verify_password
from app.modules.academics.models import (
    AcademicYear,
    Enrollment,
    SchoolClass,
    TeachingAssignment,
)
from app.modules.audit.models import AuditLog
from app.modules.auth.schemas import LoginInput, RegisterInput
from app.modules.users.models import AuthSession, User
from app.modules.users.repository import find_by_email


def register(session: Session, payload: RegisterInput) -> User:
    school_class = session.scalar(
        select(SchoolClass)
        .join(AcademicYear)
        .where(
            SchoolClass.id == payload.class_id,
            SchoolClass.is_active.is_(True),
            AcademicYear.is_active.is_(True),
            select(TeachingAssignment.id)
            .where(
                TeachingAssignment.class_id == SchoolClass.id,
                TeachingAssignment.is_active.is_(True),
            )
            .exists(),
        )
    )
    if school_class is None:
        raise HTTPException(422, "Select an available class.")
    user = User(
        id=uuid4(),
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="student",
    )
    try:
        with session.begin_nested():
            session.add(user)
            session.flush()
            session.add(Enrollment(student_id=user.id, class_id=school_class.id))
            session.flush()
    except IntegrityError:
        raise HTTPException(
            409,
            "Registration could not be completed. The email may already be registered.",
        ) from None
    return user


def login(session: Session, payload: LoginInput, settings: Settings):
    user = find_by_email(session, payload.email)
    valid = verify_password(payload.password, user.password_hash if user else None)
    if not valid or user is None or not user.is_active:
        raise HTTPException(401, "Email or password is incorrect.")
    now = datetime.now(UTC)
    session_id = uuid4()
    token, expires = issue_token(user.id, session_id, settings, now)
    csrf = secrets.token_urlsafe(32)
    session.add(
        AuthSession(
            id=session_id,
            user_id=user.id,
            csrf_hash=csrf_digest(csrf),
            expires_at=expires,
        )
    )
    session.add(
        AuditLog(
            actor_id=user.id,
            action="login",
            resource_type="auth_session",
            resource_id=session_id,
            details={},
        )
    )
    session.flush()
    return user, token, csrf, expires
