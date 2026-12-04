# Current implementation and runtime status

**Scheduling update (2026-12-04):** Immediate/server-timed and future scheduling, minute-only 24-hour controls, preset/custom duration and calculated close are verified in Firefox and Chromium. Four actual late-entry/automatic-close scenarios passed; 170 backend / 61 frontend tests, lint, type checking and production build pass. See [scheduling.md](scheduling.md) for actual evidence and limits. Earlier reports below retain their historical scope.

**Current critical verification:** Ownership migration `4b72c8d901ef` is applied; schema drift checks pass. The full 32-step graphical fresh-teacher workflow and existing fictional-teacher browser checks passed against real services. 152 backend / 55 frontend tests, lint, type checking and production build pass. See [critical-functional-audit.md](critical-functional-audit.md) for the stale-process root cause, actual screenshots, API matrix and optional branches explicitly not verified live.

The earlier status below is historical evidence, not acceptance of the corrected new-teacher workflow.



**Final scope/readiness update:** English only; Albanian is postponed. The final isolated rerun passed **121 backend tests and 11 frontend tests**, without integration/build/lint/browser/inference execution. See [final-readiness.md](final-readiness.md) for current offline findings, limits and four-process startup commands. Earlier runtime results below are historical evidence.

Updated 2026-12-03. **The port conflict and English inference runtime blockers are resolved. The real English development workflow passed. Albanian support is officially postponed to a future version. The user-approved Qwen3 candidate was installed and benchmarked alongside the original.** This is a local educational project, not a production-readiness claim.

## Previously verified runtime state

- QuizAI FastAPI owns localhost:8000; Vite serves localhost:5173. The actual API identity and /health, /health/ready, /docs, /redoc and /api/v1/ai/status were verified. The idle conflicting polymarket-bot.service was gracefully stopped; the user disabled it, and inactive/disabled status was confirmed. PostgreSQL and Ollama were not stopped or reinstalled.
- Existing quizai PostgreSQL authentication, SELECT 1, complete schema verification and Alembic drift checks pass. There are 20 application tables. Initial revision 690b6da5543c and current head 1f65f78845a9 remain unchanged. No new database or migration was needed for batch recovery.
- Existing private configuration and JWT secret were preserved. New bounded inference options are centralized in Settings/.env. Revocable cookie auth, CSRF/origin checks, Argon2id, role/resource access and release guards remain in place.
- Existing qwen3.5:2b (Q8_0) is retained. Cold preload took 92.8–95.5 seconds in the measured independent sequences; warm structured generation succeeded for one and three questions. The application job generated/persisted three real questions via single-question checkpoints. Real individual regeneration passed after duplicate/exclusion improvements and preserved other questions.
- Genuine progress, per-batch persistence, explicit resume, limited retries, model capability-aware options, compact scope-index mapping, separate preload/inference timeouts and one-worker inference serialization are implemented. Completed checkpoints can finish without AI. Core readiness uses lightweight database checks; full physical inspection remains in diagnostics.
- Teacher review caught factual/wording errors and a curriculum mapping issue. Draft questions can now be reassigned only to an already selected quiz snapshot; a regression test rejects unselected curriculum. Published content remains immutable.

## Real development workflow

The user explicitly authorized clearly identified fictional development records. One labelled teacher, two labelled students, a development academic period/A1/History assignment, WWI/WWII curriculum and assessment records were created in the existing database. Credentials/state remain in ignored backend/.env.workflow (0600); reports contain no credentials. No unrelated records were deleted.

[The executed workflow report](verification/workflow-report.json) confirms real generation provenance, registration/approval/curriculum, review/editing/approval, scheduling, pre-opening rejection, identical questions/options, answer autosave, refresh-style/reauthentication recovery without more time, one attempt, early submission lock, hidden direct scores/exports/summary before expiry, deadline rejection, automatic finalization, repeat-safe results, Decimal scores 6.67/10 and 3.33/10, private history, totals/rankings and CSV.

The first closed run was preserved when its chapter mismatch was found. A new development draft copied its already generated and factually reviewed content with explicit source metadata; teacher reassignment corrected the WWI/WWII snapshots before publication. The full timed two-student workflow passed again. The copy does not claim fresh inference. The [original report](verification/workflow-original-report.json) remains as evidence of the earlier run.

Real Firefox checks passed for actual teacher/student form login, API-backed dashboards/results, the student’s own result count and mobile document overflow. [Browser report](verification/browser-report.json), [teacher results](verification/teacher-results.png), [student history](verification/student-history.png), [mobile history](verification/student-history-mobile.png). The timed answer/refresh assertions used real HTTP sessions rather than a full browser click-through of every assessment control.

## Tests and checks

- Backend unit suite: **117 passed**, including existing tests and new configuration, cold loading, compact contract, batch checkpoint/retry/recovery, duplicate, language guard, redaction, auth/AI isolation and curriculum reassignment regressions.
- Opt-in read-only PostgreSQL/schema/Ollama/SQL-shape checks: **3 passed**.
- Frontend suite: **11 passed across 7 files**; type checking, Oxlint and production build pass.
- Ruff checks/formatting, pip compatibility, Alembic current/history/check and safe connection diagnostics pass. One upstream Starlette HTTPX transport deprecation warning remains; it is not a test failure.
- During real AI work, liveness/readiness/docs/AI-status and authenticated class lookup returned 200 in measured 0.019–0.366 seconds. [Evidence](verification/core-during-inference.json).
- Full benchmark results, sampled RAM/swap/CPU-only allocation and skipped cases are in [runtime-investigation.md](runtime-investigation.md). No failed or skipped inference case is reported as passed.

## Historical Albanian findings — postponed scope

The original smoke response claimed language=sq but was English and contained a factual error. Localized prompting plus an obvious-opposite-language guard was added. The second smoke response used Albanian-like text but was incoherent/factually unusable. Both diagnostic artifacts are explicitly marked failed manual reviews; neither was stored as an assessment question. Structural validation is not language or factual certification. Further expensive attempts were stopped.

The measured English model works only with teacher review and is not yet accepted for the full bilingual goal. Three verified lightweight alternatives, estimated memory requirements, licenses, exact tags and optional installation commands are in the runtime report. The user approved qwen3:1.7b-q4_K_M (1.4 GB, Q4_K_M). It is now installed alongside the original; its measured text throughput/memory and exact-schema English smoke are promising. The loose benchmark JSON case failed on excess count/truncation, so larger counts were skipped. See the report for the separate Albanian application check. The application default remains unchanged pending quality acceptance.

## Other limits and scope

General administrative editing screens for periods/classes/subjects/assignments remain controlled-import/API work; several advanced result filters are API-only. Broad concurrency stress, exhaustive desktop/mobile assessment interactions and real-school operational/privacy review are not complete. No official grades are altered. No Docker, SQLite, separate test database, cloud AI, RAG, document ingestion, Redis/Celery or WebSockets were introduced.

Backend/frontend processes were left available for the user. Temporary verification browsers were stopped. No remote push or deployment was performed. Exact installed dependencies remain in requirements/lockfiles and dependencies.md. See README.md for startup, worker, initialization and controlled academic setup commands.

Approved Qwen3 follow-up: the candidate was installed alongside qwen3.5:2b after explicit approval. Its preload was 8.956 s and its exact-schema English smoke passed in 34.023 s. The Albanian smoke was structurally valid in 60.359 s but failed educational review (incoherent content and copied instructions). No generated diagnostic question was persisted, no default model was changed, and the bilingual quality blocker remains. See [the runtime report](runtime-investigation.md#approved-qwen3-follow-up).
