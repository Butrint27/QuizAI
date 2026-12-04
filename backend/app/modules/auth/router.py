from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_session
from app.core.config import Settings
from app.modules.academics.models import AcademicYear, SchoolClass, TeachingAssignment
from app.modules.auth import service
from app.modules.auth.dependencies import current_user
from app.modules.auth.schemas import (
    LoginInput,
    PasswordInput,
    ProfileInput,
    RegisterInput,
    UserOutput,
)
from app.modules.users.models import User

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.get("/classes")
def registration_classes(session: Annotated[Session, Depends(get_session)]):
    classes = session.scalars(
        select(SchoolClass)
        .join(AcademicYear)
        .where(
            SchoolClass.is_active.is_(True),
            AcademicYear.is_active.is_(True),
            select(TeachingAssignment.id)
            .where(
                TeachingAssignment.class_id == SchoolClass.id,
                TeachingAssignment.is_active.is_(True),
            )
            .exists(),
        )
        .order_by(SchoolClass.name)
        .limit(500)
    )
    return [
        {
            "id": item.id,
            "name": item.name,
            "grade_level": item.grade_level,
            "academic_year_name": item.academic_year.name,
        }
        for item in classes
    ]


@router.post("/register", response_model=UserOutput, status_code=201)
def register(payload: RegisterInput, session: Annotated[Session, Depends(get_session)]):
    return service.register(session, payload)


@router.post("/login", response_model=UserOutput)
def login(
    payload: LoginInput,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
):
    settings = Settings()
    user, token, csrf, expires = service.login(session, payload, settings)
    secure = settings.app_env != "development"
    response.set_cookie(
        "quizai_session",
        token,
        httponly=True,
        secure=secure,
        samesite="strict",
        expires=expires,
        path="/",
    )
    response.set_cookie(
        "quizai_csrf",
        csrf,
        httponly=False,
        secure=secure,
        samesite="strict",
        expires=expires,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return user


@router.get("/me", response_model=UserOutput)
def me(response: Response, user: Annotated[User, Depends(current_user)]):
    response.headers["Cache-Control"] = "no-store"
    return user


@router.post("/logout", status_code=204)
def logout(
    request: Request, response: Response, user: Annotated[User, Depends(current_user)]
):
    request.state.auth_session.revoked_at = datetime.now(UTC)
    response.delete_cookie("quizai_session", path="/")
    response.delete_cookie("quizai_csrf", path="/")


@router.patch("/me", response_model=UserOutput)
def edit_profile(
    payload: ProfileInput,
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[User, Depends(current_user)],
):
    user.first_name = payload.first_name
    user.last_name = payload.last_name
    session.flush()
    return user


@router.post("/change-password", status_code=204)
def change_password(
    payload: PasswordInput,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[User, Depends(current_user)],
):
    from fastapi import HTTPException
    from sqlalchemy import update

    from app.core.security import hash_password, verify_password
    from app.modules.users.models import AuthSession

    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(401, "Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    response.delete_cookie("quizai_session", path="/")
    response.delete_cookie("quizai_csrf", path="/")
