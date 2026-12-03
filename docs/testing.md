# Testing and verification

There is one persistent application database, quizai. No separate test database or TEST_DATABASE_URL is required. Ordinary unit/UI tests do not connect to PostgreSQL or invoke actual inference. No test uses SQLite.

## Backend unit tests

```bash
cd backend
source .venv/bin/activate
python -m pip check
python -m pytest tests/unit -v
ruff check app scripts tests alembic
```

Coverage includes private settings and error redaction, engine options, commit/rollback/cleanup, initializer secret idempotence and literal value preservation, missing database configuration, migration failure/success/unexpected-table safety, mocked diagnostics, readiness independent of AI, schema model metadata, Argon2id, JWT expiration/signature, session revocation and CSRF, registration restrictions, assignment authorization, enrollment decisions, publication option/schedule validation, attempt deadlines/submission, Decimal scoring, early result privacy, export formula injection, worker retry/stale-job handling, finalization retry behavior and avoiding transactions during inference.

Current executed backend result: 117 passed. One upstream Starlette warning recommends its newer HTTPX transport package; the existing required HTTPX integration and tests still function. These mocked/unit tests do not prove PostgreSQL constraints under concurrent execution or full integration correctness.

## Read-only live checks

```bash
python -m scripts.initialize
alembic current
alembic history
alembic check
python -m scripts.check_connections
QUIZAI_LIVE_CHECKS=1 python -m pytest tests/integration -v
```

Initialization is the explicit migration operation, not a test reset. It was repeated successfully. Initial revision 690b6da5543c and additive auth revision 1f65f78845a9 were applied to the initially empty existing database. Schema checks verify columns/types/defaults/nullability, PKs, FKs, unique/check constraints, partial/expression indexes, guard functions and enabled trigger definitions. Diagnostics return nonzero for required failures and suppress driver/secret details.

The opt-in integration tests execute read-only PostgreSQL/schema inspection, Ollama tags/model checks, and authorized result list/summary SQL with nonexistent in-memory identities under SET TRANSACTION READ ONLY. They do not insert, delete or reset academic records. Without QUIZAI_LIVE_CHECKS=1 they are skipped, not passed. Latest executed opt-in result is recorded in implementation-status.md.

## Frontend

```bash
cd frontend
npm run test
npm run typecheck
npm run lint
npm run build
```

Eleven current tests verify failed status requests, cookie/CSRF write headers, session-expiry signaling, server-based countdown expiry, unauthenticated route redirection, published question field locking, teacher approval payloads and native submission-dialog cancellation. They use Vitest, jsdom, React Testing Library and user-event. The production build splits results chart code from the initial UI.

## Real development and browser verification

The latest user request explicitly authorized persistent fictional development records. This supersedes the earlier lack of authorization for those records. The one-time scripts.verify_workflow scenario used actual HTTP authentication, the existing quizai database and real local Ollama. It verified registration/approval/curriculum/draft/generation, duplicate-safe individual regeneration, teacher editing, publication, identical student questions/options, autosave, unchanged timing after reauthentication/refresh-style reload, early result locks including exports/summary, expiry rejection, automatic finalization, idempotency, exact Decimal scores, history, rankings, CSV and unauthorized access rejection.

A final review found a question/chapter mismatch in the first closed development run. It was preserved. scripts.correct_development_scope copied already generated/reviewed content with explicit provenance to a fresh development draft; the new teacher curriculum reassignment control corrected the mapping, and the full timed workflow passed again. No fresh AI generation is claimed for the copy. Both closed runs remain historical data rather than being reset or deleted. The private .env.workflow file contains credentials/state and is ignored, mode 0600. Do not rerun a completed immutable schedule as a reset fixture.

scripts.verify_browser uses the installed Firefox's native Marionette protocol with an isolated temporary profile, without installing drivers. Actual teacher/student form login, API-backed dashboards/results, a student's own history count and mobile document overflow checks passed. The timed answer/refresh scenario used real HTTP sessions; it was not an exhaustive browser click-through of every assessment control. Screenshots and JSON reports are under docs/verification.

## Inference measurements and quality limits

Independent benchmark artifacts separate cold loading from warm inference. At stable context 2048, structured one/three-question cases passed (32.570/74.705 seconds); five timed out at 90 seconds and ten was skipped. A changing-context test caused a new cold load; it is not counted as proof of JSON incompatibility. The application now preloads with a separate finite budget and persists validated single-question batches.

Albanian smoke attempts did not meet educational acceptance: first English text was mislabeled sq; then localized instructions produced incoherent Albanian-like content. Both are explicitly marked failed manual reviews despite structural validity, and neither was persisted as quiz content. New tests protect localized prompting and obvious language mismatches. The user subsequently approved Qwen3; that candidate was installed and measured separately, with no default change. Its baseline JSON benchmark failed on excess count/truncation; the exact application-schema English smoke passed. Follow-up evidence is in the runtime report. Teacher fact/curriculum/language review is still required for every generated question.

Routine unit tests remain offline, and opt-in integration tests remain read-only. The explicit development scenario is outside ordinary pytest fixtures and never resets the persistent database. Concurrency safeguards have unit/transactional workflow evidence, not a comprehensive multi-worker stress test.

Approved Qwen3 follow-up: the candidate was installed alongside qwen3.5:2b after explicit approval. Its preload was 8.956 s and its exact-schema English smoke passed in 34.023 s. The Albanian smoke was structurally valid in 60.359 s but failed educational review (incoherent content and copied instructions). No generated diagnostic question was persisted, no default model was changed, and the bilingual quality blocker remains. See [the runtime report](runtime-investigation.md#approved-qwen3-follow-up).

## Final unit-only verification

The final scope excludes Albanian investigation. Full backend rerun: **121 passed** (117 baseline plus four worker lease/lock cases); frontend: **11 passed across seven files**, zero failures/skips in both. No integration, browser, real-service, inference, load, build, lint or TypeScript command was rerun. See [final readiness](final-readiness.md) for exact results and coverage limits.
