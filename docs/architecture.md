# Architecture

QuizAI is a native local monorepo: a React/Vite client, a synchronous FastAPI modular monolith, PostgreSQL/Psycopg, and Ollama over HTTPX. No container infrastructure, cloud AI, SQLite, Redis, Celery or WebSockets is introduced.

## Backend

Feature modules own authentication/users, academics, curriculum, quizzes, AI jobs, attempts, results and audit models. Shared infrastructure lives in core (typed settings, security, safe exceptions and local auth throttling), db (metadata, pooled engine, transaction lifecycle, schema diagnostics and migration configuration), and api (request-session dependency). Routers validate typed input, call business services and expose role-specific fields. Repositories provide reusable identity and assignment queries. Simple list queries remain near their feature routes; this is a pragmatic modular monolith rather than a generic repository abstraction for every SELECT.

One cached synchronous SQLAlchemy engine per process uses Psycopg, pool_pre_ping, five pooled connections plus five overflow, a five-second connection/pool timeout and UTC. Each request or worker transaction owns its own Session. Success commits; failures roll back; all paths close. Database-dependent route handlers are ordinary synchronous functions so FastAPI runs them off the event loop. Shutdown disposes the engine. Runtime startup never migrates.

Alembic owns every application table and guard function/trigger. Initialization uses the existing quizai database, an advisory transaction lock and a strict preflight. It will not provision or reset databases or adopt unversioned existing tables. The complete model registry is imported for standalone workers, scripts and migrations.

## Security

Student registration validates actual active classes, Gmail format, names, matching passwords and a 12–128 character password policy. Public registration rejects extra fields including teacher role. Pending enrollment does not allow assessment participation. Teacher accounts are created only through the interactive local script; teaching assignments are imported explicitly from user-supplied academic configuration.

Passwords use Argon2id. JWTs contain subject, issued-at, expiry, issuer, audience and a UUID session identifier; decoding explicitly allows HS256. An HTTP-only SameSite=Strict cookie carries the token. Server-side auth_sessions allow logout, account disable and password changes to revoke access. A separate readable CSRF cookie is sent as an X-CSRF-Token header and checked against the session's SHA-256 digest. All API writes also require an explicitly allowed Origin. Cookies use Secure outside development. Tokens are never stored in localStorage. Profile input cannot change roles or academic scores. Password change revokes all sessions; signing in restores the same saved attempts without changing deadlines.

The local single-process auth limiter permits ten login/registration requests per remote IP per minute, bounded to 5,000 tracked clients. It resets on restart and is not a distributed production rate limiter. Validation responses omit submitted inputs so passwords cannot appear in error payloads. Database parameters and raw driver exceptions are never exposed. CORS allows only configured frontend origins with credentials.

## Generation and assessment processing

The generation worker claims persistent jobs with SKIP LOCKED, records an owner and lease, bounds claims and batch attempts, and recovers expired leases. Validated question batches and safe failure codes persist in job JSONB; one QuizAI inference worker owns an AUTOCOMMIT session advisory lock. Cold loading and inference both occur outside database transactions, with separate bounded budgets. A compact exact-count wire format maps scope indexes to identities on the server. Results are validated for count, scope, language configuration, option uniqueness, correct index and duplicates across batches. Saving checks job owner, quiz state and draft revision; late work cannot overwrite a published/cancelled/edited draft. Whole generation and individual regeneration share the same job lifecycle. Model output is never automatically approved.

Publication locks the quiz and checks all questions. PostgreSQL guards serialize content edits with publication and preserve published content. Students receive deterministic question/option order with an explicit whitelist excluding correctness and explanations. The server uses a common close timestamp; refresh and reauthentication do not extend it. Answer writes use attempt locking, expected revisions, composite foreign keys and a PostgreSQL clock/deadline guard.

The finalization worker is independent of Ollama. It claims expired quizzes, locks quiz then attempts, scores persisted answers with Decimal and ROUND_HALF_UP at the final result, creates unique results, finalizes attempts and closes the quiz in one transaction. Release queries require the common deadline, closed state and released result, for both teacher and student paths including exports/summary. Absence is reported separately, not inserted as a zero score.

## Frontend

Feature-based React pages use React Router, Auth Context, TanStack Query, native Fetch, React Hook Form/Zod for authentication, Lucide icons and a lazy-loaded Recharts results chart. Cookies carry authentication; browser state holds no signing or database secrets. Query state is cleared on logout/session expiry. Pages cover sign-in/registration/profile, teacher/student dashboards, assignment/student review, curriculum, draft creation, generation polling, teacher question review/scheduling, student attempts and released results. A setup/diagnostic page remains at /system.

The approved indigo/violet, slate sidebar, pale background and green status palette is retained. Responsive layouts, actual loading/error/empty states and a native modal dialog support interaction. Academic display dates use Europe/Belgrade; schedule input explicitly uses the browser timezone and submits UTC offsets. Server timestamps and a monotonic browser countdown provide timer display; backend/PostgreSQL checks remain authoritative.

## Verification limits

Both existing migrations remain unchanged. Runtime optimization made actual English generation and individual regeneration pass, followed by a real two-student development workflow. Real Firefox login/results and mobile layout checks passed. Clearly labelled fictional records were explicitly authorized and retained; no unrelated data was deleted. The original closed development run was preserved after a curriculum mapping issue was found; a corrected copy was separately verified using reviewed content with explicit provenance. Albanian educational quality remains unaccepted, and broad concurrent-worker stress/exhaustive browser coverage is not claimed. See runtime-investigation.md and implementation-status.md.

Draft review now includes a curriculum-snapshot selector constrained to quiz_topics. Published content remains immutable. Core readiness checks identity, query, revision and required tables; complete column/constraint/index/trigger verification remains in initialization and diagnostics. The current database statement timeout is five seconds. Model-specific options remain inside the AI layer; changing models does not alter auth, scoring, schedules or schema.
