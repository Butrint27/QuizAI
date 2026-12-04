# QuizAI V2 implementation report

This report covers the requested local V2 rebuild. PASS refers to implemented behavior actually verified in the linked scenarios, not a claim of production, security or educational-content certification. See [testing and evidence](testing-and-verification.md) for the complete 30-scenario mapping and scope limits.

## 1. Initial repository and database findings — PASS

The repository contained extensive uncommitted V1 work, legacy migration chains, separate worker commands and delayed result-release behavior. PostgreSQL's public schema was inspected before migration: it contained no application tables, Alembic version, sequences or custom types. The user-cleared schema required no further deletion. Existing PostgreSQL and Ollama services were available. Hardware was an i5-6300U with approximately 8 GB RAM and Intel HD 520 graphics.

All 196 preserved V1 files were copied byte-for-byte into `archive/v1-before-v2`, including the prior uncommitted implementation, tests, scripts and relevant configuration sources. The SHA-256 manifest was independently rechecked: zero mismatches. No Git reset, database recreation or record reset was performed.

Evidence: `verification/v2-phase0`, `verification/v2-phase11/archive-integrity.json`.

## 2. Removed obsolete V1 components — PASS

Active V1 backend modules, migration chain and tests were replaced with the V2 modular implementation and clean migrations. The previous quizzes/results split, separate generation/finalization worker commands, delayed-release workflow and legacy frontend pages/routes were retired from the active application. Nine obsolete V1 scripts were removed only after their archived byte hashes matched. The normal terminal-shutdown checker was retained; V2 integrity/quality scripts were added.

The active frontend has no Environment dashboard feature. A case-insensitive search of its source found no remaining Environment feature reference. Necessary `.env`/Vite configuration remains intact. Historical V1 documentation and archived source remain explicitly historical rather than being silently destroyed or treated as V2 verification.

## 3. Preserved configuration and resources — PASS

Existing database credentials and JWT signing secret were preserved privately. Missing `SCHOOL_ACCESS_CODE` was securely generated once and persisted in backend `.env`; it is not returned by an API or placed in frontend configuration. Both `.env` files remain private/ignored. No `.env.example` was introduced.

The school timezone was set to the requested `Europe/Pristina` display label, using `Europe/Belgrade` IANA rules for conversion because Pristina is not an installed tzdb identifier. The configured model is the already installed `qwen3:1.7b-q4_K_M`. Both installed models, including `qwen3.5:2b`, were preserved; no Ollama model was downloaded. Existing runtime dependencies were reused. Playwright 1.65.3 was added as a development dependency and installed from the existing cache for reproducible browser checks.

## 4. Final backend architecture — PASS

FastAPI/Pydantic modular monolith with SQLAlchemy 2, Psycopg/PostgreSQL and Alembic. Modules: auth, academics, curriculum, assessments, attempts, grading, ai and audit. Authorization is enforced in backend services, not inferred from navigation. Request transactions commit before successful responses. Shared roster/permission/scoring/effective-grade functions avoid incompatible interpretations across pages.

One deadline loop and one bounded generation loop run inside the API lifespan. Ollama HTTP requests are asynchronous and cancellable. PostgreSQL locks serialize attempts, publication, enrollment decisions and generation claims. A generation run's job ID and attempt number must match before it may checkpoint, write output or fail; an old cancelled run cannot adopt a quick retry. Database interruptions retry terminal-state persistence before another claim.

Normal operation requires only API and Vite terminals. Multiple API workers/distributed execution are intentionally outside this local single-process design. Details: [architecture](v2-architecture.md).

## 5. Final frontend architecture — PASS

React/Vite/TypeScript/Tailwind with TanStack Query, RHF/Zod forms, Lucide icons, shared UI primitives and lazy-loaded feature pages. Teacher navigation has seven items; student navigation has five. Available assessments lead the student dashboard. Grade/result computation stays on the backend.

Shared components cover cards, labeled forms, error/loading/empty states, dialogs and pagination. Per-account query keys, cache clearing and authentication epochs prevent stale responses crossing sessions. Autosave distinguishes pending/error/confirmed state; offline messaging explains the continuing server deadline. Responsive tables use local scroll regions. The original indigo/slate palette is retained. Details: [frontend design](frontend-design-system.md).

## 6. Final database schema — PASS

21 business tables plus Alembic's version table; clean current head `v20000000004`. The schema includes shared academics, approved teaching/enrollment relationships, curriculum, quizzes/questions, independent sessions, historical participants, attempts/answers, grading scales/corrections, generation jobs and audit logs.

JSONB stores four stable A/B/C/D options and validated policies. Numeric/Decimal stores grades; timezone-aware timestamps store UTC. Unique and composite foreign keys protect contextual identity. RESTRICT prevents destructive academic cascades. The participant ledger and correction ledger are deliberate additions supporting missing work, transfers and immutable audit history. Read-only integrity and schema parity checks pass. Details: [schema](database-schema.md), `verification/v2-phase11/database-integrity.json`.

## 7. Authentication — PASS

Website teacher registration with school code; student registration with dynamic classroom selection and pending membership; normalized unique email; Argon2 password hashes; revocable JWT sessions; HttpOnly/SameSite cookies; CSRF and authorized-Origin checks; login/registration throttling; profile editing; password changes revoking sessions; logout; guarded account deactivation preserving academic records. Deactivating students withdraws active/pending memberships rather than leaving unreviewable active requests. No administrator role or seeded password exists.

Actual website checks cover both teachers, four required students, a disposable profile/password/deactivation account and session revocation. Unit tests cover validation and token/password rules.

## 8. Teacher functionality — PASS

Shared academic setup, owned classrooms, teaching requests/owner approval, student enrollment/transfer review, safe ownership transfer, covered chapters/topics, classroom-derived assessment eligibility, manual/AI question creation, review/approval, publication summary and scheduling, live participation/grades, deadline extension/early closure, independent retakes, duplication, archiving, private gradebook, filters/CSV and audited corrections/excusals.

The owner approves membership and teaching requests; ownership never grants another teacher's private subject grades. This was verified even after temporarily transferring A1 ownership to Mathematics and back.

## 9. Student functionality — PASS

Website registration/login, approved subjects inherited from classroom, pending-status explanation, automatically available/upcoming assessments, server-authorized entry, shared remaining-time clock, revisioned autosave/change/clear, refresh recovery, irreversible submission, immediate original grade and explanation review, effective correction feedback, private grade history/subject progress/provisional GPA, profile/password/deactivation, enrollment/transfer request and pending-request cancellation.

A teacher-resolved missing entry appears in grade history without inventing an Attempt. Restoring it to unresolved missing appends another correction and creates no zero grade.

## 10. CRUD operations — PASS in recorded authorized and denied cases

| Resource | Supported and verified operation |
|---|---|
| Profile/account | Create/read/update, password, deactivate |
| Years/semesters | Year creates two semesters; read/edit/archive with manager/dependency restrictions |
| Classrooms/subjects | Shared create/read/edit/archive; owner/manager guards |
| Teaching assignments | Request/read/approve/reject/archive; re-request archived assignment and owner reapproval |
| Enrollments | Request/read/approve/reject, incoming transfer, cancel pending, owner withdrawal; historical records retained |
| Chapters/topics | Create/read/edit/coverage/archive/restore with assignment authorization |
| Assessments | Draft create/read/edit/delete; duplicate, publish, independent reopen and archive completed work |
| Draft questions | Manual/AI create, read/edit, reorder, remove, regenerate and approve |
| Grading scales | Create/read/edit/archive; frozen published policies unaffected |
| Grade corrections | Append/read reasoned corrections, excuse, resolve missing and restore original effective state; no destructive audit edits |
| Answers | Create/update/clear before deadline/submission; immutable afterward |

Evidence spans phases 3–11, especially `resource-crud-results.json`, `profile-crud-results.json` and `missing-resolution-results.json`. Active dependencies prevent unsafe shared-resource archival. Published content is frozen at publication; unopened session schedules remain editable. Duplication supplies an editable draft for content changes.

## 11. Grading logic — PASS

The default thresholds are 97 A+ / 4.0, 93 A / 4.0, 90 A− / 3.7, 87 B+ / 3.3, 83 B / 3.0, 80 B− / 2.7, 77 C+ / 2.3, 73 C / 2.0, 70 C− / 1.7, 67 D+ / 1.3, 63 D / 1.0, 60 D− / 0.7 and 0 F / 0.0.

Exact cross-multiplied ratios determine boundaries; display rounding cannot promote a letter. Equal question weights produce Decimal earned points rounded once to two places, percentage to six places and explicit correct/incorrect/unanswered counts. Every session freezes its grading policy and maximum points.

Submission immediately persists the original result and releases answer review. Closure never recalculates submitted scores. Corrections append the actor/time/reason/feedback/prior effective projection while the original Attempt remains unchanged. Never-started work remains missing without an automatic zero. Practice/default retakes and excused entries do not contribute course points. Course totals use included earned/possible points; the school default scale maps subject totals. Provisional GPA equally weights graded subjects within a year, not quiz grade points.

Actual examples include 2/3 = D, correction to 2.50/3 = B with original D retained, natural-expiry 1/3 with two unanswered, and practice exclusion. All default boundaries and 8/10 = B− are tested.

## 12. Ollama integration — PASS for pipeline/recovery; educational accuracy requires review

Existing local `qwen3:1.7b-q4_K_M`, English only, one question at a time, bounded context/output/thread count, finite HTTP timeouts, durable queued/loading/generating/validating/completed/failed/cancelled states, individually committed progress, cancellation, up to three claimed runs, restart recovery and manual continuation. Prompts contain selected curriculum rather than student identities. AI never grades students.

Real generation persisted an unapproved question. Its first full persisted job interval was approximately 123 seconds; the final fast-cancel/retry regression completed the new run in about 106 seconds. These are local observations, not a performance guarantee. A controlled unused-local-port test verified unreachable-Ollama failure without stopping Ollama or modifying `.env`. The final regression proves that cancelled run 1 preserves content and fresh run 2 completes. The initial cancellation-race evidence remains explicitly marked failed and superseded by the corrected regression.

A generated distractor was too broad: structural schema validation does not establish educational correctness. Teacher review/approval is mandatory. Albanian quality is **NOT VERIFIED** and not claimed.

## 13. Security protections — PASS in recorded functional checks

DB-backed role/session checks, ownership/assignment-scoped services, private subject-grade joins, backend-derived classroom eligibility, CSRF/Origin protection, safe validation errors, no password/code/token serialization, per-request transaction boundaries, immutable submitted answers/results, expected-revision conflict checks, unique attempt/answer constraints, RESTRICT relationships and CSV formula neutralization.

Tests reject cross-student/cross-teacher result access, non-owner enrollment approval, unauthorized shared-resource archival, missing CSRF, stale answer revision and published-question modification. A formal security penetration test and production TLS deployment are **NOT VERIFIED**.

## 14. Responsive design — PASS within actual tested widths

Chromium passed 80 route/viewport combinations at 1366/768/390/320 CSS pixels with no overflow, JavaScript exceptions or HTTP 5xx errors. Firefox passed real routing, date/time publication, midnight rollover, student autosave/refresh/immediate-result workflows and desktop/tablet/mobile layout. Native headless Firefox's minimum window here is 450px; its 390/320 requests did not produce those smaller viewports. That limitation is explicitly recorded; true 320/390 coverage comes from Chromium.

Labeled controls, visible focus, native modal behavior, a skip link, active navigation, explicit answer-state text and mobile navigation controls are implemented. Screen-reader certification is **NOT VERIFIED**.

## 15. Backend tests — final recorded output is authoritative

**PASS:** 54 unit tests passed after adding the generation run-fencing regression. Ruff lint/format and dependency consistency pass. The final saved quality gate reruns these checks; PostgreSQL schema parity and nine read-only record-integrity checks are recorded separately. No test was disabled to obtain a pass.

## 16. Frontend tests/build — final recorded output is authoritative

**PASS:** 10 Vitest/RTL tests pass, including auth/registration form behavior, immediate scheduling without a client timestamp, incomplete/invalid scheduling, school timezone conversion and invalid/DST-gap dates. Lint, TypeScript and production build pass. Route splitting removes the earlier initial-chunk warning; the main JS entry is approximately 458 kB before gzip. See `verification/v2-phase11/quality-gates.json` for exact outputs.

## 17. Browser verification — PASS in the mapped scenarios

All 30 required scenarios have actual V2 browser evidence; [the verification table](testing-and-verification.md#required-30-scenarios) maps each to saved programs/results. Chromium supplied the complete scenario sequence and 80-route responsive sweep. Firefox independently exercised real scheduling and a full student attempt, including refresh and immediate answer review. Separate Chromium account contexts and isolated Firefox profiles were used. Data was persisted in the real PostgreSQL database. No mock backend stood in for these workflows.

Supplemental checks cover transfer preservation, effective corrections/GPA, late entry, extension, early closure, natural expiry, ownership/private-grade isolation, archive/CRUD and database/card statistics.

## 18. Remaining limitations and retained verification data

- **NOT VERIFIED:** large-school load/performance, production hosting/TLS/security penetration testing, exhaustive browser/OS/assistive-technology combinations, Albanian educational quality.
- **NOT IMPLEMENTED by design:** distributed/multiple-worker deployment, administrator role, cloud AI, Redis/Docker and official transcript/GPA certification; these are outside the requested local V2 scope.
- **PASS:** original V1 files/secrets/models preserved; all new fictional verification records and their archive/transfer/correction history retained. Scratch year/subject/classroom resources are archived. Required A1/A2 identities and grade history remain reviewable. These are labeled development records, not production seeds; no database cleanup reset was performed.
- The API must be running for background generation/finalization. On restart, overdue sessions finalize and interrupted running jobs become recoverable. PostgreSQL and Ollama have independent lifecycles.
- Immediate feedback can reveal answers while classmates are still participating. This requested V2 policy is clearly stated before publication/reopening.

## 19. Exact installation, migration and startup commands

Existing runtime installations/private `.env` files are reused. For dependency installation only:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
python3 -m venv .venv  # Only on a fresh checkout without the existing venv.
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cd /home/butrint/Documents/GitHub/QuizAI/frontend
npm ci
```

For an explicit migration upgrade, inspect the database/revision and preserve any valuable data first; normal startup does not migrate or reset:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
alembic current
alembic upgrade head
alembic check
```

Normal terminal 1:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/backend
source .venv/bin/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Normal terminal 2:

```bash
cd /home/butrint/Documents/GitHub/QuizAI/frontend
npm run dev
```

Open http://localhost:5173. No separate worker terminals. Ctrl+C stops that foreground server and its children; it does not stop unrelated PostgreSQL/Ollama services or a separately launched copy. Do not detach these development commands or configure automatic restart. Never publish backend `.env` or private verification identities.

## 20. Final project status

Final consolidation status is recorded in [implementation progress](implementation-progress.md), [quality output](verification/v2-phase11/quality-gates.json), [database integrity](verification/v2-phase11/database-integrity.json) and [terminal shutdown](verification/terminal-shutdown.json). The requested single-process local V2 workflows have been implemented and tested in the recorded scenarios. This is not a blanket production-readiness or educational-content certification. No excluded/unverified capability is presented as completed functionality.

**PASS — final handoff:** all verification-owned API/Vite instances are stopped. Ports 8000 and 5173 are independently confirmed FREE; no owned server process or terminal-check child remains. Evidence: `verification/v2-phase11/final-port-state.json`. No commit, push or deployment was performed.
