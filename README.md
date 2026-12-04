# QuizAI V2

Local classroom assessments with shared academic configuration, teacher-approved English questions, PostgreSQL persistence and immediate individual grades. The V2 local workflows have passed the recorded acceptance checks; see [implementation progress](docs/implementation-progress.md) and [actual verification](docs/testing-and-verification.md). Historical V1 reports describe a different implementation.

## Start in two terminals

Use the existing PostgreSQL `quizai` database, installed Ollama service/model, private `backend/.env` and `frontend/.env`. Normal startup requires no additional worker terminal.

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

Open http://localhost:5173. Ctrl+C stops the foreground command and its children. API lifespan cancellation stops its generation/deadline tasks. Do not detach commands or run multiple copies. PostgreSQL and Ollama retain their independent service lifecycles. API/Vite never auto-restart themselves. Vite uses a strict port and will report an occupied port rather than silently using another.

## Configuration and database

Dependencies are installed. For a fresh checkout, create `backend/.venv`, install `backend/requirements-dev.txt`, and run `npm ci` in `frontend`. Use Python 3.13 and a Node version supported by Vite 8. No Docker, SQLite, cloud AI, separate test database or model download is needed.

Keep the existing private PostgreSQL Psycopg URL (`postgresql+psycopg`, local port 5432, database `quizai`) in `backend/.env`. Never put it in frontend configuration. `JWT_SECRET_KEY` and `SCHOOL_ACCESS_CODE` are securely generated and persisted if missing, preserving existing values. The school code is backend-only: obtain it privately from your existing `.env` and provide it to authorized teachers. No default accounts/passwords are seeded. Teacher and student registration are available through the website.

The existing installed model is `qwen3:1.7b-q4_K_M`; both installed models were preserved. English is the verified initial language. AI generates one question at a time with bounded context/output, timeouts and a PostgreSQL-backed job ledger. Every generated question requires human review/approval. The pipeline does not guarantee educational correctness and never grades answers.

V2 began from the user-cleared empty schema. Its clean migration chain starts at `v20000000001`; archived V1 migrations must not be applied to this schema. Before upgrading an existing database, inspect its revision and back up valuable data. From `backend`:

```bash
alembic current
alembic upgrade head
alembic check
```

Migrations are explicit; ordinary API startup does not reset data or migrate automatically. Readiness reports migration requirements. There are 21 business tables plus `alembic_version`.

## First classroom

Register a teacher using the school code. In Settings → Academic configuration, select/create a shared academic year and subjects. A year has two semesters. Create a classroom (grade 6–12); its creator is the owner. In Subjects, request your classroom/subject/semester assignment. The owner approves other teachers' requests. Students register into the shared classroom and the owner approves their enrollment in Students.

Mark chapters/topics covered in your subject curriculum. Create an assessment, add questions manually or generate locally, review/approve every question, then review the schedule/roster summary and publish. Students see available assessments first on their dashboard. Each submission immediately releases that student's original score and answer review; classmates may still be participating. Retakes are independent sessions and default to practice/no extra academic credit.

Gradebook shows only the requesting teacher's subjects. Ownership does not grant another teacher's private grades. Corrections require a reason and append history without rewriting automated results. Missing students receive no automatic zero. Course totals exclude practice/excused entries; GPA is provisional and equally weights subject totals.

## Verification and architecture

```bash
cd backend
.venv/bin/python -m pytest tests/unit -q
cd ../frontend
npm test
npm run lint
npm run typecheck
npm run build
```

Live browser programs in `frontend/e2e` use separately registered fictional development accounts against the real PostgreSQL database. They intentionally create labeled academic records, and are not seed data for ordinary users. Their private fixture state is ignored in `backend/.env.v2-verification`; do not publish it. Read the verification report before rerunning phase programs because several build on earlier immutable submissions.

[Architecture](docs/v2-architecture.md) · [Schema](docs/database-schema.md) · [Business rules](docs/business-rules.md) · [Frontend design](docs/frontend-design-system.md) · [Verification](docs/testing-and-verification.md) · [Detailed implementation report](docs/v2-implementation-report.md).

The modular monolith is designed for one API process in local development. Generation and deadline processing run inside its lifespan. Horizontal deployment or multiple Uvicorn workers requires a deliberate worker-ownership design first. Archived V1 source, including all prior uncommitted work, is retained byte-for-byte in `archive/v1-before-v2` with its SHA-256 manifest. Old documentation outside these V2 documents remains historical.
