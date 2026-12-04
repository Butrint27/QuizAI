> Current corrective evidence: [critical functional audit](critical-functional-audit.md). Its real graphical acceptance and 152/55 test results supersede the earlier scope below.

# Final startup readiness review — 2026-12-03

> Historical unit-only readiness review. The subsequent [critical teacher functional audit](teacher-functional-audit.md) identified missing graphical academic setup, implemented corrections, and now requires the ownership migration plus fresh-teacher live acceptance. This earlier report does not certify that workflow.


## Readiness decision

The backend and frontend are configured and ready to start, subject to the existing PostgreSQL and Ollama services being available and the configured ports being free. No startup blocker was identified by this offline review and isolated unit testing. Current real service connectivity and port availability were not retested, so this is not a live-startup guarantee.

The accepted scope is English question generation. Albanian support is officially postponed; it is not a blocker for this scope. No application feature, frontend design, schema, dependency, secret, default model or academic record was changed in this pass. No servers/workers were started or stopped, models downloaded, migrations executed, or real inference attempted.

## Verified during this review

| Area | Findings and verification boundary |
|---|---|
| Backend architecture | Modular monolith: core/api/db, feature modules for users/auth/academics/curriculum/quizzes/AI/attempts/results/audit, and separate workers. One FastAPI entry point, app.main:app. All 50 application Python modules imported successfully; mapper configuration resolved. Python source parsed. No duplicate application entry point or startup-critical missing module found. |
| Backend dependencies | Existing Python 3.13 virtual environment used. Installed runtime package versions matched requirements.txt, including FastAPI, Uvicorn, SQLAlchemy, Psycopg, Alembic and Pydantic Settings. Development test dependencies ran successfully. requirements-dev.txt includes runtime requirements. No pyproject.toml is required by the existing requirements/pytest.ini setup. |
| FastAPI configuration | Routers, credentialed CORS, Origin/CSRF enforcement, rate limiting, redacted validation/database handlers, transactional session dependency and shutdown engine disposal reviewed. Ordinary startup performs no migrations or seeding. API bind command uses 127.0.0.1:8000; browser/API URL remains localhost:8000. |
| Frontend | Feature-based React architecture, main.tsx/App.tsx, protected workspace and teacher routes, QueryClient/auth state, assets, TypeScript project references and imports reviewed. All local TypeScript import targets resolved; this is a file-resolution check, not a new TypeScript compiler run. React/Tailwind v4 Vite plugins configured; localhost:5173, strictPort=true. |
| npm dependencies | package-lock.json root declarations match package.json; all declared direct packages are installed. Existing npm test/dev scripts are correct. No npm install/ci or lockfile rewrite performed. |
| Environment | backend/.env and frontend/.env exist; settings load successfully. PostgreSQL/Psycopg URL targets quizai at localhost:5432. JWT signing secret validates and remains unchanged; the private backend environment bytes were unchanged by the settings inspection, and no subsequent operation edited that file. No values were printed. Public API URL is http://localhost:8000/api/v1, CORS includes http://localhost:5173. Git ignores both environments and private development state. No .env.example created. |
| Database configuration | SQLAlchemy metadata registers 20 tables and 33 foreign-key constraints. Models, relationships, primary/foreign/composite/unique/check constraints, indexes and migration guards reviewed. Transactions commit or roll back and always close; integrity errors are redacted conflicts, SQLAlchemy failures become safe unavailable errors. Pooled connections have bounds/pre-ping. No database connection or academic write was made for this review. |
| Migration configuration | Offline Alembic script inspection confirms one head 1f65f78845a9, descending from initial 690b6da5543c. env.py uses the complete model registry and configured existing database. Physical database revision/schema remain previously verified, not freshly queried. No upgrade, autogenerate, drift check or destructive command executed. |
| JWT/authentication | HS256 issuer/audience/expiry checks, server-side revocable sessions, active-user checks, Argon2id password verification, CSRF protection, role/resource authorization and password-change revocation reviewed; existing isolated tests passed. Cookies remain HttpOnly/SameSite Strict and Secure outside development. |
| Ollama | localhost:11434 and default qwen3.5:2b preserved. Load timeout 180 s, inference read timeout 180 s, context 2048, output limit 1024, batch size one, retries at most three, two threads and requested keep-alive 120 s remain configured. Capability-aware options, compact exact-count JSON, validation/duplicates, teacher approval, durable checkpoints and explicit recovery reviewed with mocked tests. No actual inference/model-discovery request made. |

Machine-readable offline findings: [final-static-review.json](verification/final-static-review.json). Import inspection blocked SQLAlchemy Engine.connect to prevent accidental live database access.

## Mandatory processes

Starting only FastAPI and Vite is insufficient for the complete application. Run four foreground processes in separate terminals:

1. FastAPI serves application/auth/API requests.
2. Vite serves the local frontend.
3. Generation worker claims and processes durable AI jobs and regeneration. Required whenever those features are used; otherwise requests remain queued.
4. Finalization worker calculates and releases results for expired assessments. Required for the complete assessment/result workflow, including early submissions.

There is no separate scheduler. Server-time predicates control opening/closing; the finalizer polls expired assessments. Workers are not launched inside FastAPI. Generation uses short transactions, expired leases, revision/owner checks, bounded retries/checkpoints, and a session advisory lock in AUTOCOMMIT mode. Finalization uses row locking/skip-locked and unique results to prevent duplicate work and never invokes Ollama. Unit tests verify transitions, recovery, saved-progress validation, finalization/idempotency, no transaction during inference, lease claiming and advisory-lock cleanup. Mocked SQL checks do not establish real concurrent PostgreSQL behavior.

## Newly executed unit tests

| Command | Actual result |
|---|---|
| backend/.venv/bin/python -m pytest tests/unit -v, initial full run | 117 passed, 0 failed, 0 skipped; 3.38 s |
| Same interpreter, tests/unit/test_workers.py -v after coverage additions | 8 passed, 0 failed, 0 skipped; 0.45 s |
| backend/.venv/bin/python -m pytest tests/unit -v, final full run | **121 passed, 0 failed, 0 skipped; 2.38 s** |
| frontend: npm test -- --reporter=verbose | **11 passed across 7 files, 0 failed, 0 skipped; 6.13 s** |

One existing upstream Starlette warning concerns its HTTPX test-client transport. It did not fail tests; no new dependency was introduced to silence it. Four additional backend cases cover claiming/reclaiming with retry counts 0/2/3 and advisory-lock release after a processing exception. No assertion was weakened or test disabled. No application defect or failing test required a runtime correction.

Backend unit coverage includes authentication/configuration, academic scope, model constraints, transaction rollback/cleanup, privacy/release conditions, deterministic Decimal scoring, mocked AI failures/validation, partial batch recovery and worker behavior. Frontend tests cover unauthenticated routing, session-expiry events, cookie/CSRF writes/API configuration, failed status responses, server-based countdown, confirmation cancellation, question editing/approval/curriculum selection, and genuine generation progress/resume. Full AuthProvider state transitions, student AttemptPage radio/autosave/result rendering and all React Query transitions do not have dedicated comprehensive component tests; those paths were code-reviewed, with earlier real workflow/browser evidence only where documented. No claim of complete coverage is made.

Tests used mocked dependencies and temporary unit configuration. They did not invoke PostgreSQL integration tests, actual inference, external services, browser automation, persistent scenario scripts or academic record mutation.

## Previously verified, not rerun

Earlier PostgreSQL/schema/migration drift checks, real English generation, the corrected two-student timed workflow, deterministic released results/CSV/privacy checks, and Firefox login/results/mobile checks are recorded in [runtime-investigation.md](runtime-investigation.md). Earlier Ruff, frontend Oxlint/type checking/production build and dependency compatibility checks passed. They were reviewed as prior evidence, not rerun in this pass. No current service readiness or free-port claim follows from these historical results.

## Corrections and remaining limitations

Corrections are documentation and test coverage only: README now gives four independent fresh-terminal commands, worker necessity, prerequisites, login/provisioning and safe shutdown; the obsolete frontend template README now points to actual QuizAI instructions. No application code/configuration change was needed. Albanian is postponed; no further investigation was performed. Existing language-related regression tests were retained as part of the complete unit suite.

English AI output still requires teacher fact/curriculum review and approval. The current hardware has limited RAM and CPU-only inference, so latency varies. General academic administration remains an explicit import mechanism; some advanced result filters are API-only. Email ownership verification, broad load/concurrency certification, exhaustive browser assessment interaction and production deployment/security/operations validation remain outside this local readiness result. A privileged local PostgreSQL account remains development configuration and must be reviewed before deployment.

## Exact startup and shutdown

Prerequisites: existing PostgreSQL at localhost:5432, existing migrated quizai database and private URL/JWT configuration, existing Ollama at localhost:11434 with qwen3.5:2b, existing backend/.venv and frontend/node_modules. Do not reinitialize/migrate/download merely to start. If an owned previous QuizAI process still occupies a port, stop it in its terminal before starting another. Do not kill unrelated applications.

Terminal 1:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/frontend
npm run dev
```

Terminal 3:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m app.workers.generation
```

Terminal 4:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m app.workers.finalization
```

Open http://localhost:5173 using localhost consistently for configured cookie/CORS behavior. Teachers use their existing credentials. To explicitly create a new teacher, from backend with the environment active run `python -m scripts.create_teacher`; identity and password are prompted privately. This command writes a teacher/audit record and was not executed in this review. Students register through the UI with a Gmail address and configured class, then await teacher approval. Teaching assignments use the documented approved import.

Stop each application/worker foreground process with Ctrl+C in its own terminal. Keep PostgreSQL and Ollama running. Do not delete/reset data. Durable saved answers/jobs persist; interrupted running work can recover after its lease expires. No automatic service installation or reboot startup is configured by this review.
