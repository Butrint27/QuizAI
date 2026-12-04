# QuizAI

Education meets artificial intelligence. A local educational assessment platform using React + Vite + TypeScript + Tailwind v4, FastAPI, PostgreSQL and local Ollama.

**Final scope: English question generation.** Albanian support is postponed to a future version. The architecture, frontend design, database and default `qwen3.5:2b` model are preserved. See the [final readiness review](docs/final-readiness.md) for newly executed unit results and the distinction from earlier live verification.

**Current verification:** The 32-step fresh-teacher graphical workflow and existing fictional-teacher compatibility passed against the running services. The ownership migration is applied at `4b72c8d901ef`; 152 backend and 55 frontend tests, lint, type checking and build pass. See the [critical functional audit](docs/critical-functional-audit.md) for actual screenshots, runtime diagnosis and explicit live-coverage limits.

## Prerequisites and installation

Use the existing PostgreSQL and Ollama installations. The user-created `quizai` database is the only persistent application database. Do not create another database or reset existing data. Python 3.13, a Node version compatible with Vite 8 and npm are required. Dependencies are already installed in this workspace; the following commands are for a fresh checkout.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Use `backend/.env` for private configuration. It currently contains the user-provided local PostgreSQL/Psycopg connection URL; never copy it into source, documentation or frontend settings. The URL must use the `postgresql+psycopg` scheme, localhost:5432 and database `quizai`. Percent-encode special characters in URL credentials. SQLAlchemy's `URL.create` is appropriate if constructing a URL from separately entered values. No placeholder credentials are accepted as real configuration.

The temporary local PostgreSQL `postgres` account is supported as requested. Use a dedicated restricted database role before real deployment. No password or server configuration was changed. `.env` and generated dependency directories are ignored by Git.

```bash
python -m scripts.initialize
alembic current
alembic history
alembic check
python -m scripts.check_connections
```

Initialization preserves existing configuration and a valid JWT secret, creates a secret securely if missing, authenticates to the existing database, rejects unexpected/unversioned tables, applies migrations transactionally and verifies revision/schema. It never creates databases, resets records or migrates during ordinary server startup. Its private configuration file uses mode 0600. Repeating initialization is safe. No `.env.example` or separate test database is used.

Initial migration: `690b6da5543c`. Current head including academic ownership: `4b72c8d901ef` (parent `1f65f78845a9`). There are 20 application tables. See [physical schema](docs/database.md), [architecture](docs/architecture.md) and [API contracts](docs/api.md).

## Teacher account and academic setup

Initial teacher provisioning remains an explicit local operation:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m scripts.create_teacher
```

The command prompts for the identity and a hidden password; no default account/password is installed. After authentication, ordinary academic setup is graphical: open **Academic management**, then create/select an academic year, semester, class, subject and teaching assignment. The teacher association is the current authenticated teacher. Configure chapters/topics and class completion in Curriculum, then create/review/schedule an English assessment. Students register through the website, choose an eligible class with its year label, and await teacher approval.

**Schema status:** Ownership migration `4b72c8d901ef` is applied and drift checks pass. It adds ownership without claiming or deleting legacy records. The existing CLI academic importer remains for explicit legacy administration; ordinary teacher setup is graphical and has passed the real-browser acceptance in the [critical functional audit](docs/critical-functional-audit.md).

## Starting the application from fresh terminals

Use the existing virtual environment and installed npm dependencies. PostgreSQL must already be available on localhost:5432 with the existing `quizai` database and migrations; Ollama must be available on localhost:11434 with the already installed `qwen3.5:2b`. Keep the existing private backend/.env and frontend/.env. No installation, initialization, migration, model download or secret regeneration is required for an ordinary start. If a previous QuizAI process already owns the port, stop it in its terminal first; do not terminate unrelated applications.

Run each block in its own terminal. **Four processes are required for the complete workflow.** FastAPI does not embed either worker, and Vite only serves the frontend.

**Stopping:** Press Ctrl+C in the terminal running the backend or frontend. Each command runs in the foreground and releases its port when shutdown finishes. No QuizAI auto-restart service is configured. Ctrl+C affects that terminal’s foreground process group; it cannot stop another copy launched in a different terminal. Do not use `&`, `nohup` or a service manager for these development commands. Workers have their own terminals and stop separately with Ctrl+C. Verification tooling must stop every API/Vite instance it starts before handing control back to you.

Terminal 1 — mandatory FastAPI backend:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 — mandatory frontend:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/frontend
npm run dev
```

Terminal 3 — required for AI generation and regeneration (otherwise jobs stay queued):

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m app.workers.generation
```

Terminal 4 — required for automatic assessment finalization and released results:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m app.workers.finalization
```

There is no separate scheduler process. Assessment opening/closing eligibility is checked against server time; the finalization worker polls for expired assessments. Both workers use the same existing database. They can be omitted only when their respective workflows are not needed, so they are not optional for complete operation.

Open **http://localhost:5173**. Use `localhost` consistently in the browser: the configured credentialed CORS origin is http://localhost:5173, and the frontend API URL is http://localhost:8000/api/v1. Vite's strict port setting prevents an unnoticed switch to another port. API documentation is http://localhost:8000/docs; liveness is /health and database-backed readiness is /health/ready. These URLs are usage instructions, not fresh live connectivity checks from the final unit-only review.

Teachers sign in with an existing teacher email/password they already know. No password is printed or reset. To provision a new teacher explicitly, use a separate terminal:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m scripts.create_teacher
```

The approved command prompts for identity and a hidden password, creates a teacher and audit record, and rejects duplicate email addresses. Do not run it merely to start the app. Ordinary teachers create their own teaching assignments through Academic management as described above. Students use Register, a Gmail address and an available class; enrollment starts pending and requires teacher approval. Email ownership is not verified.

Stop each of the four foreground processes with **Ctrl+C** in its own terminal. Do not delete files, reset the database, stop PostgreSQL/Ollama, or disable their services. Saved records and batch checkpoints remain durable; an interrupted generation lease can be reclaimed after expiry when its worker restarts. An inference already running in Ollama may take its bounded interval to finish.

## Verification

The final pass executes isolated unit tests only:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m pytest tests/unit -v
```

```bash
cd /home/butrint/Documents/GitHub/QuizAI/frontend
npm test
```

No PostgreSQL integration tests, real-service smoke checks, browser automation, assessment workflows or inference benchmarks are part of this final pass. Existing build/lint/type checking results were reviewed, not rerun. Earlier live evidence remains in the [runtime report](docs/runtime-investigation.md); it does not establish current connectivity. See [testing](docs/testing.md) and [final readiness](docs/final-readiness.md).

## Security and limitations

JWT cookies are HttpOnly and SameSite=Strict, with Secure enabled outside development. Authenticated writes require a CSRF header tied to the server-side session, and all API writes require a configured Origin. Passwords use Argon2id; sessions are revocable and expire after 30 minutes by default. Tokens are not stored in localStorage. Reauthentication restores saved attempts without extending their deadlines. Password changes revoke all sessions.

Teacher/student scope and release conditions are enforced by the backend; published content and answer deadlines also have database guards. Scores use Decimal, equal-weight correct answers and final ROUND_HALF_UP rounding to two decimal places. Incorrect/unanswered answers earn zero; absence creates no automatic zero result. CSV text is protected against spreadsheet formula injection. Earned points do not alter official school grades.

The existing model is retained, with a separate bounded preload budget. At context 2,048, one structured question took 32.6 seconds and three took 74.7 seconds in the independent benchmark; five exceeded 90 seconds, so ten was skipped. The default is sequential batches of one, with validated partial progress saved for recovery. These are measured examples, not latency guarantees.

Teacher review caught factual/wording errors and a question/chapter mismatch. The interface now allows a teacher to select the correct existing curriculum snapshot while the quiz is still a draft; published content remains immutable. The original closed development run was retained, and a corrected copy using the previously generated/reviewed content was tested separately without claiming new inference for that copy.

Albanian-specific prompting and a guard against obvious opposite-language stems are implemented, but the current model did not produce acceptable Albanian educational content in the bounded smoke tests. Structural validity and a language label do not establish language quality or facts. The user subsequently approved Qwen3; it is installed alongside the original and its [benchmark results](docs/runtime-investigation.md#approved-qwen3-follow-up) are recorded separately. The application default remains unchanged.

The English development workflow passed with real services, including early locked results, finalization, privacy and CSV. Real Firefox checked teacher/student form login and API-backed results; timed answering/refresh assertions were exercised using real HTTP sessions. Large-scale concurrency, exhaustive browser interaction, multilingual quality, and general administrative editing screens remain outside the verified result. Do not treat the local project as production-ready.

## Local AI configuration

Initialization preserves existing values and adds missing non-secret settings in backend/.env. The model is selected only through OLLAMA_MODEL; changing it requires backend/worker restart, not migrations or frontend/scoring changes.

| Setting | Current default |
|---|---|
| OLLAMA_BASE_URL | http://localhost:11434 |
| OLLAMA_MODEL | qwen3.5:2b (existing installation) |
| OLLAMA_LOAD_TIMEOUT_SECONDS | 180 |
| OLLAMA_TIMEOUT_SECONDS | 180 (inference read) |
| OLLAMA_CONNECT_TIMEOUT_SECONDS | 5 |
| OLLAMA_CONTEXT_SIZE | 2048 |
| OLLAMA_OUTPUT_TOKEN_LIMIT | 1024 |
| OLLAMA_BATCH_SIZE | 1 |
| OLLAMA_RETRY_LIMIT | 3 |
| OLLAMA_NUM_THREADS | 2 |
| OLLAMA_KEEP_ALIVE_SECONDS | 120 |
| OLLAMA_THINK | false, sent only to a thinking-capable model |

A resumed job keeps its original model and validated progress. To use a newly configured model, create a new generation job. No transaction is held during model loading or inference. Multiple QuizAI workers serialize inference through a session advisory lock; other Ollama applications are not stopped.

## Explicit development verification

The user-authorized fictional records are labelled QuizAI Dev, under a development academic period. Credentials and state are in ignored backend/.env.workflow (private JSON, mode 0600). No credentials appear in reports. The original and corrected closed assessments are retained as history; routine tests do not reset them.

Evidence is in docs/verification/workflow-report.json and browser-report.json. scripts.verify_workflow performs the one-time persistent scenario; it is not a database-reset fixture, and its completion command refuses to overwrite an already published schedule. scripts.correct_development_scope records the explicitly copied provenance. The historical browser and benchmark scripts are retained as evidence tools; they are not normal startup commands and were not run in the final verification. No further language investigation is in current scope.

## Troubleshooting

- **Database not configured:** add the correct private DATABASE_URL; do not invent credentials or change the server password.
- **Readiness 503:** run diagnostics and explicit initialization; inspect migration/schema mismatch before changing anything. Unexpected tables cause initialization to stop safely.
- **Port 8000 occupied:** inspect the listener and close/reconfigure its owning application deliberately. Do not kill unrelated processes automatically.
- **No classes or assignments:** create a real teacher, then import your academic configuration explicitly.
- **No generation progress:** start the generation worker and verify local inference, not just model discovery. Failed jobs stop after bounded retries; request a new generation job after correcting the underlying issue.
- **Results remain locked:** the common closing time must pass and the finalization worker must complete. Check that worker and the database; Ollama is not required for scoring.
- **Expired session:** sign in again and reopen the existing attempt. Saved answers and the original deadline remain authoritative.

Approved Qwen3 follow-up: the candidate was installed alongside qwen3.5:2b after explicit approval. Its preload was 8.956 s and its exact-schema English smoke passed in 34.023 s. The Albanian smoke was structurally valid in 60.359 s but failed educational review (incoherent content and copied instructions). No generated diagnostic question was persisted, no default model was changed, and Albanian support is postponed to a future version. See [the runtime report](docs/runtime-investigation.md#approved-qwen3-follow-up).

Start only one API on port 8000. The earlier transient `quizai-api.service` was stopped; this scheduling update does not create or enable a replacement service. If Uvicorn reports address already in use, inspect the existing listener before starting a duplicate.

Assessment publishing supports **Start immediately** (server-timed) and **Schedule for later**, with minute-only 24-hour controls, preset/custom duration and a calculated closing time. Scheduling uses the clearly displayed browser timezone; other school pages continue displaying Europe/Belgrade. See [scheduling verification](docs/scheduling.md).
