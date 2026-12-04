# QuizAI V2 testing and verification

These are V2 results from actual execution against the existing local PostgreSQL `quizai` database, Vite, FastAPI and installed Ollama. V1 reports are historical. No application workflow was replaced with mocked responses. The tiny HTTP transport unit test is a controlled timeout check, not evidence about real model behavior.

## Quality gates

The final command output and exit codes are retained in `verification/v2-phase11/quality-gates.json`:

| Gate | Actual final result |
|---|---|
| Backend unit regression | 54 tests passed |
| Backend Ruff lint and formatting | PASS |
| Python dependency consistency | PASS |
| Frontend Vitest/RTL | 10 tests |
| Frontend lint and TypeScript | PASS |
| Vite production build | PASS; route splitting keeps initial JS below 500 kB |
| PostgreSQL schema parity | Head `v20000000004`; no new upgrade operations |
| Read-only record integrity | Nine checks; 21 business tables plus version table |
| Archive preservation | 196 SHA-256-verified files; zero mismatches |
| Terminal Ctrl+C/restart | Two cycles per normal command; no surviving children or occupied ports |

The final implementation report records the completed local consolidation and its scope limits. `quality-gates-resolved-import-order-failure.json` preserves the earlier lint failure caused by different import classification from repository/backend working directories. `backend/ruff.toml` explicitly identifies `app` as first-party; both invocation locations now agree.

## Required 30 scenarios

PASS means the listed scenario was implemented and actually exercised. The table maps the user-required cases to saved browser programs and evidence. Positive workflows use the website; unauthorized-request checks use real HTTP requests in the associated isolated browser account context.

| # | Scenario | Result | Evidence |
|---|---|---|---|
| 1 | Both teachers register through website | PASS | v2-phase2; phase2_auth.py |
| 2 | One shared A1 per year | PASS | v2-phase3; database integrity |
| 3 | History and Mathematics teach the same A1 | PASS | v2-phase3; owner approval |
| 4 | Students register into correct classrooms | PASS | v2-phase3; four separate identities |
| 5 | Classroom-owner approval | PASS | v2-phase3; v2-phase9 |
| 6 | Approved students inherit assigned subjects | PASS | v2-phase3; final PG/card comparison |
| 7 | Pending students cannot access assessments | PASS | v2-phase6; listing/start denial |
| 8 | History teacher creates an A1 assessment | PASS | v2-phase4/5; manual website questions |
| 9 | Both approved A1 students receive it automatically | PASS | v2-phase6 |
| 10 | A2 student does not receive it | PASS | v2-phase6 |
| 11 | Entry requires no individual per-assessment approval | PASS | v2-phase6 |
| 12 | Server autosave/clear works | PASS | v2-phase6; Firefox attempt |
| 13 | Answers survive refresh | PASS | v2-phase6; Firefox attempt |
| 14 | Pre-submission correct answers cannot be retrieved | PASS | v2-phase6 whitelist/pending result checks |
| 15 | First student submits during active session | PASS | v2-phase6 |
| 16 | Immediate correct letter grade | PASS | 2/3 = D under default policy; v2-phase6 |
| 17 | Teacher sees grade within five-second poll | PASS | v2-phase6 teacher monitor |
| 18 | Second student continues participating | PASS | v2-phase6 |
| 19 | Post-submission correct/incorrect review | PASS | v2-phase6; Firefox result screenshot |
| 20 | Mathematics cannot read History grades | PASS | v2-phase6 and v2-phase11 ownership-transfer check |
| 21 | Repeated submission is idempotent | PASS | v2-phase6; unique attempt integrity |
| 22 | Expired attempt finalizes saved work | PASS | Natural one-minute expiry; v2-phase7/expiry-results.json |
| 23 | Reopen creates independent session | PASS | v2-phase7; Firefox |
| 24 | Previous grades remain intact | PASS | Closure/retake/correction/archive checks |
| 25 | Transfer preserves academic history | PASS | v2-phase9; outbound and return transfer |
| 26 | Permitted frontend CRUD | PASS | v2-phase4/5/7/9; v2-phase11 profile/resource CRUD |
| 27 | Unauthorized CRUD rejected | PASS | Cross-teacher curriculum, non-owner approval, private grades, shared-subject manager and published-question checks |
| 28 | Dashboard counts match PostgreSQL | PASS | v2-phase11/dashboard-statistics.json |
| 29 | Configured installed model generates questions | PASS | v2-phase8/live-generation.json; final cancellation regression |
| 30 | AI failure is recoverable | PASS | Real unreachable local dependency, persisted failure, visible retry/manual controls; successful retry regression |

## Additional actual checks

- Future scheduling in Firefox, incomplete-date disablement, 24-hour controls, school timezone conversion and 23:55 → 00:15 midnight rollover.
- Rescheduling an unopened session to an authoritative immediate opening.
- Late entry shares the original deadline; extension updates every unfinished attempt; closure rejects further answers.
- Stale expected answer revisions return 409 rather than overwriting newer work.
- Never-started students remain missing without an automatic zero or synthetic Attempt.
- Append-only correction/excusal, student feedback, original-result retention, explicit missing resolution and restoration.
- Practice retakes excluded from course points and GPA; subject totals/GPA read from persisted grades.
- Filtered gradebook CSV downloads only authorized matching students/subjects and neutralizes spreadsheet formula prefixes.
- Website profile update, password/session revocation, deactivation, pending-request cancellation and owner withdrawal.
- Academic year/semester, subject and classroom create/edit/archive; assignment archive/request/owner reapproval; policy edit/archive; draft duplicate/question edit/reorder/remove/delete; completed assessment archive retains grades.
- Ownership transfer to Mathematics still does not permit access to History grades.

## Browsers and responsive coverage

Chromium: 80 actual route/viewport combinations, covering 14 teacher and 6 student routes at 1366, 768, 390 and 320 CSS pixels. No page overflow, JavaScript exceptions or HTTP 5xx responses in the passing sweep. Mobile menu open/close was exercised. Screenshots live in `verification/v2-phase11`.

Installed Firefox: real page routing, login, school-date/time scheduling, future publication, midnight summary, student participation, autosave, refresh and immediate answer review. Desktop and tablet window sizes were exercised. Native headless Firefox enforces a 450px minimum window on this machine: requested 390/320 windows therefore tested the mobile layout at an actual 450px viewport. The evidence records this limitation; it does not claim native Firefox 320px verification. Chromium provides true 320/390 checks.

Native labeled inputs/selects/dialogs, visible focus, a skip link, active navigation and explicit answer outcome text are implemented. Screen-reader/assistive-technology certification and exhaustive browser/OS combinations are **NOT VERIFIED**.

## Defects found and corrected during V2 acceptance

| Finding | Correction and verification |
|---|---|
| Reporting filter tried `session_id` inside a DTO whose field is `id` | Corrected projection; filters, actual CSV, private reports and route sweep pass |
| Grading-policy threshold table overflowed at 320px | Accessible table scroll region; all 80 checks pass |
| Ruff import ordering depended on working directory | Explicit first-party configuration; both canonical lint paths pass |
| Rapid AI cancellation/retry could let the old run continue | Matching `(job_id, attempt_number)` required for all running checkpoints/saves/failures; queued is excluded. Real regression records cancelled run 1 and completed fresh run 2. Initial race evidence is preserved and explicitly marked failed in v2-phase8/retry-results.json |
| Corrected missing work had no result Attempt to link to | Student card links to its grade/correction history; real explicit-resolution and audited-restoration check passes |

The initial model question had an overly broad distractor. Structural validation is not educational fact checking. It remained unapproved; teacher review is mandatory. No automatic model-quality certification or Albanian support is claimed.

## Repeating checks

From repository root:

```bash
backend/.venv/bin/python backend/scripts/verify_v2_checks.py
```

Read-only live DB/contract checks, from `backend`:

```bash
.venv/bin/python -m scripts.verify_v2_integrity
.venv/bin/alembic check
```

Browser verification is written with Python Playwright 1.65.3, now included in `backend/requirements-dev.txt`, plus a native Firefox Marionette helper. Existing Chromium binaries were reused from `/tmp/quizai-browsers`; they are not application assets. On a different checkout, install development dependencies and Chromium for testing only:

```bash
cd backend
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium
```

Run normal API/Vite in the two documented foreground terminals. Existing saved fixture state is private and ignored in `backend/.env.v2-verification`. Phase programs build on earlier states and immutable submissions; do not blindly replay the initial publishing/registration phases against already completed fixtures. New acceptance runs should use fresh explicitly fictional identities. No cleanup resets the database.

The browser command used here, from repository root, was:

```bash
PLAYWRIGHT_BROWSERS_PATH=/tmp/quizai-browsers backend/.venv/bin/python frontend/e2e/phase11_route_sweep.py
```

The terminal shutdown program starts normal foreground commands itself and requires both ports free:

```bash
backend/.venv/bin/python backend/scripts/verify_terminal_shutdown.py
```

## Scope limits

This establishes the recorded local single-process workflows. Production deployment, distributed workers, load testing, Albanian educational quality, a formal security penetration test and screen-reader certification are **NOT VERIFIED** and are not presented as completed product certifications. Background generation requires the API process; deadlines resume/finalize overdue work when it restarts. PostgreSQL and Ollama remain independent services.
