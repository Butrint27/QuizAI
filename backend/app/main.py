import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.config import Settings
from app.db.session import engine
from app.modules.academics.router import router as academics_router
from app.modules.ai.router import router as ai_router
from app.modules.assessments.router import router as assessments_router
from app.modules.attempts.router import router as attempts_router
from app.modules.auth.router import router as auth_router
from app.modules.curriculum.router import router as curriculum_router
from app.modules.grading.reports_router import router as reports_router
from app.modules.grading.router import router as grading_router

settings = Settings()


@asynccontextmanager
async def lifespan(_app):
    from app.background.deadlines import deadline_loop
    from app.modules.ai.worker import generation_loop

    tasks = (
        [
            asyncio.create_task(deadline_loop(), name="quizai-deadlines"),
            asyncio.create_task(generation_loop(), name="quizai-generation"),
        ]
        if settings.background_enabled
        else []
    )
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        engine().dispose()


app = FastAPI(title="QuizAI V2", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def origin_guard(request: Request, call_next):
    if (
        request.url.path.startswith("/api/")
        and request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("origin") not in settings.cors_origins
    ):
        return JSONResponse(
            {"detail": "Use an authorized application origin."}, status_code=403
        )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(IntegrityError)
async def conflict(_request, _error):
    return JSONResponse(
        {
            "detail": "This record conflicts with an existing academic identity or integrity rule."
        },
        status_code=409,
    )


@app.exception_handler(SQLAlchemyError)
async def unavailable(_request, _error):
    return JSONResponse(
        {"detail": "Database unavailable. Retry shortly."}, status_code=503
    )


@app.get("/health")
def health():
    return {"application": "QuizAI V2", "status": "ok"}


@app.get("/health/ready")
def ready():
    try:
        with engine().connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar()
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        from app.core.config import ROOT

        expected = ScriptDirectory.from_config(
            Config(str(ROOT / "alembic.ini"))
        ).get_current_head()
        if revision != expected:
            return JSONResponse({"status": "migration_required"}, status_code=503)
        return {"status": "ready"}
    except SQLAlchemyError:
        return JSONResponse({"status": "migration_required"}, status_code=503)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request, error):
    return JSONResponse(
        {
            "detail": "Check the form values.",
            "errors": [
                {
                    "field": ".".join(str(p) for p in item["loc"][1:]),
                    "message": item["msg"],
                }
                for item in error.errors()
            ],
        },
        status_code=422,
    )


app.include_router(auth_router)

app.include_router(academics_router)

app.include_router(curriculum_router)

app.include_router(assessments_router)
app.include_router(grading_router)

app.include_router(attempts_router)

app.include_router(reports_router)

app.include_router(ai_router)
