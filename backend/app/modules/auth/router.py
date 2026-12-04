import secrets
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select, update

from app.api.dependencies import DB, Authenticated
from app.core.config import Settings
from app.core.rate_limit import limit
from app.core.security import csrf_digest, hash_password, issue_token, verify_password
from app.modules.academics.models import AcademicYear, Classroom, Enrollment
from app.modules.audit.service import audit
from app.modules.auth.models import AuthSession, User
from app.modules.auth.schemas import (
    Deactivate,
    Login,
    Password,
    Profile,
    StudentRegistration,
    TeacherRegistration,
    UserOutput,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.get("/classrooms")
def classrooms(db: DB):
    return [
        {
            "id": c.id,
            "name": c.name,
            "grade_level": c.grade_level,
            "academic_year": y.name,
        }
        for c, y in db.execute(
            select(Classroom, AcademicYear)
            .join(AcademicYear, AcademicYear.id == Classroom.academic_year_id)
            .where(Classroom.is_active.is_(True), AcademicYear.is_active.is_(True))
            .order_by(AcademicYear.starts_on.desc(), Classroom.name)
        )
    ]


def account(db, payload, role):
    user = User(
        id=uuid4(),
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=payload.email,
        password_hash=hash_password(payload.password.get_secret_value()),
        role=role,
    )
    db.add(user)
    db.flush()
    audit(db, user.id, "registered", user.id, {"role": role})
    return user


@router.post("/register/teacher", response_model=UserOutput, status_code=201)
def register_teacher(payload: TeacherRegistration, request: Request, db: DB):
    limit((request.client.host, "registration"), 20)
    if not secrets.compare_digest(
        payload.school_access_code.get_secret_value().encode(),
        Settings().school_access_code.get_secret_value().encode(),
    ):
        raise HTTPException(403, "The school access code is incorrect.")
    return account(db, payload, "teacher")


@router.post("/register/student", response_model=UserOutput, status_code=201)
def register_student(payload: StudentRegistration, request: Request, db: DB):
    limit((request.client.host, "registration"), 20)
    room = db.get(Classroom, payload.classroom_id)
    if (
        room is None
        or not room.is_active
        or not db.get(AcademicYear, room.academic_year_id).is_active
    ):
        raise HTTPException(422, "Choose an available classroom.")
    user = account(db, payload, "student")
    db.add(
        Enrollment(
            student_id=user.id,
            classroom_id=room.id,
            academic_year_id=room.academic_year_id,
            status="pending",
            kind="enrollment",
        )
    )
    db.flush()
    return user


@router.post("/login", response_model=UserOutput)
def login(payload: Login, request: Request, response: Response, db: DB):
    limit((request.client.host, "login", payload.email), 10)
    user = db.scalar(select(User).where(User.email == payload.email))
    if (
        not verify_password(
            payload.password.get_secret_value(), user.password_hash if user else None
        )
        or user is None
        or not user.is_active
    ):
        raise HTTPException(401, "Email or password is incorrect.")
    session_id = uuid4()
    token, expiry = issue_token(user.id, session_id, Settings(), datetime.now(UTC))
    csrf = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            id=session_id,
            user_id=user.id,
            csrf_hash=csrf_digest(csrf),
            expires_at=expiry,
        )
    )
    db.flush()
    secure = Settings().app_env != "development"
    response.set_cookie(
        "quizai_session",
        token,
        httponly=True,
        secure=secure,
        samesite="strict",
        expires=expiry,
        path="/",
    )
    response.set_cookie(
        "quizai_csrf",
        csrf,
        httponly=False,
        secure=secure,
        samesite="strict",
        expires=expiry,
        path="/",
    )
    return user


@router.get("/me", response_model=UserOutput)
def me(user: Authenticated):
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, user: Authenticated):
    request.state.auth_session.revoked_at = datetime.now(UTC)
    response.delete_cookie("quizai_session", path="/")
    response.delete_cookie("quizai_csrf", path="/")


@router.patch("/me", response_model=UserOutput)
def update_profile(payload: Profile, user: Authenticated):
    user.first_name = payload.first_name
    user.last_name = payload.last_name
    return user


@router.post("/password", status_code=204)
def password(payload: Password, user: Authenticated, db: DB, response: Response):
    if not verify_password(
        payload.current_password.get_secret_value(), user.password_hash
    ):
        raise HTTPException(403, "Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password.get_secret_value())
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    response.delete_cookie("quizai_session", path="/")
    response.delete_cookie("quizai_csrf", path="/")
    audit(db, user.id, "password_changed", user.id)


@router.post("/deactivate", status_code=204)
def deactivate(payload: Deactivate, user: Authenticated, db: DB, response: Response):
    if not verify_password(payload.password.get_secret_value(), user.password_hash):
        raise HTTPException(403, "Password is incorrect.")
    if db.scalar(
        select(Classroom.id)
        .where(Classroom.owner_id == user.id, Classroom.is_active.is_(True))
        .limit(1)
    ):
        raise HTTPException(
            409,
            "Transfer classroom ownership or archive your classrooms before deactivation.",
        )
    from app.modules.academics.models import TeachingAssignment

    if user.role == "teacher" and db.scalar(
        select(TeachingAssignment.id)
        .where(
            TeachingAssignment.teacher_id == user.id,
            TeachingAssignment.status == "approved",
            TeachingAssignment.is_active.is_(True),
        )
        .limit(1)
    ):
        raise HTTPException(
            409, "Archive active teaching assignments before deactivation."
        )
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    if user.role == "student":
        db.execute(
            update(Enrollment)
            .where(
                Enrollment.student_id == user.id,
                Enrollment.status.in_(["pending", "approved"]),
            )
            .values(status="withdrawn", ended_at=datetime.now(UTC))
        )
    user.is_active = False
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id)
        .values(revoked_at=datetime.now(UTC))
    )
    response.delete_cookie("quizai_session", path="/")
    response.delete_cookie("quizai_csrf", path="/")
    audit(db, user.id, "account_deactivated", user.id)
