from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import Settings
from app.core.exceptions import DatabaseConflict, DatabaseUnavailable
from app.core.rate_limit import AuthLimiter
from app.db.diagnostics import check_database
from app.db.session import dispose_engine, get_engine
from app.modules.ai.service import check_ai
from app.modules.auth.router import router as auth_router

settings = Settings()
auth_limiter = AuthLimiter()


@asynccontextmanager
async def lifespan(app):
    yield
    dispose_engine()


app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_credentials=True,
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.exception_handler(DatabaseUnavailable)
async def database_error(request, exc):
    return JSONResponse(
        status_code=503, content={"detail": "The database is temporarily unavailable."}
    )


@app.get("/health")
def health():
    return {"status": "ok", "application": settings.app_name}


@app.get("/health/ready")
def ready():
    try:
        report = check_database(get_engine(), deep=False)
        is_ready = report.ready
    except DatabaseUnavailable:
        is_ready = False
    # No credentials, database internals, revision identifiers or driver errors.
    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={"status": "ready" if is_ready else "not_ready"},
    )


@app.get("/api/v1/ai/status")
def ai_status():
    return check_ai(settings)


@app.get("/api/v1/system/status")
def service_status():
    database = "not_configured"
    if settings.database_url:
        database = (
            "available"
            if check_database(get_engine(), deep=False).ready
            else "unavailable"
        )
    return {
        "database": database,
        **check_ai(settings),
        "assessment_workflows": "implemented_pending_acceptance_verification",
    }


app.include_router(auth_router)


@app.middleware("http")
async def browser_origin_guard(request: Request, call_next):
    if (
        request.url.path.startswith("/api/")
        and request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("origin") not in settings.cors_origins
    ):
        return JSONResponse(
            status_code=403,
            content={"detail": "Requests that change data require an allowed Origin."},
        )
    if request.method == "POST" and request.url.path in (
        "/api/v1/auth/login",
        "/api/v1/auth/register",
    ):
        key = request.client.host if request.client else "unknown"
        if not auth_limiter.allow(key):
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": "60"},
                content={
                    "detail": "Too many authentication requests. Wait a minute and retry."
                },
            )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc):
    # Pydantic error input/context may include passwords; never serialize them.
    errors = [
        {"loc": error["loc"], "msg": "Invalid value.", "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


from app.modules.academics.router import router as academics_router
from app.modules.curriculum.router import router as curriculum_router
from app.modules.quizzes.router import router as quizzes_router

app.include_router(academics_router)
app.include_router(curriculum_router)
app.include_router(quizzes_router)

from app.modules.ai.router import router as ai_router

app.include_router(ai_router)

from app.modules.attempts.router import router as attempts_router
from app.modules.results.router import router as results_router

app.include_router(attempts_router)
app.include_router(results_router)


@app.exception_handler(DatabaseConflict)
async def conflict_error(request, exc):
    return JSONResponse(
        status_code=409,
        content={
            "detail": "The change conflicts with an existing record or academic integrity rule."
        },
    )
