# Requirements and scope

The original QuizAI master specification remains authoritative except where the Phase 2 request supersedes it. The existing user-created quizai PostgreSQL database is the only persistent application database; no separate test database or TEST_DATABASE_URL is required. Tests and verification must preserve existing academic records. Phase 2 initialization assumes a database already exists, authenticates privately, applies reviewed Alembic revisions and verifies the physical schema without provisioning or resetting storage.

Required stack: React, Vite, TypeScript, Tailwind v4; Python, FastAPI, SQLAlchemy, Alembic, Psycopg; PostgreSQL and existing local Ollama. No Docker, SQLite, cloud AI, third-party authentication, Redis, Celery, WebSockets, RAG or document ingestion.

Required workflows: restricted teacher provisioning; student registration and approved enrollment; historical class transfers; class-specific curriculum; durable validated generation with teacher review; immutable publication; identical questions/options; server-controlled common deadline; revision-aware saved attempts; early submission with hidden results; Decimal scoring and idempotent finalization; delayed authorized release; rankings/statistics/academic points and CSV export. Points do not modify official school grades.

Security requirements include private .env, automatic preserved JWT secret, Argon2id, revocable authenticated sessions, role/resource authorization, CSRF/origin checks, safe errors and academic privacy. Public health checks must not leak private configuration or make core readiness depend on AI.

The English real-generation/two-student scenario and Firefox login/results checks have now passed. Complete bilingual acceptance still requires usable Albanian output, broader language/content review and the remaining concurrency/frontend scope. Implementation and actual evidence are tracked in implementation-status.md; implemented-but-unverified features are not marked as accepted.
