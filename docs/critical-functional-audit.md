# Critical functional correction — 2026-12-03

## Result and scope

**PASS: the mandatory 32-step fresh-teacher workflow and existing fictional-teacher compatibility.** These results come from the actual Firefox browser, running Vite/FastAPI, existing PostgreSQL, existing Ollama model and normal generation/finalization workers. Academic setup was performed exclusively through the graphical interface. Unit tests alone are not the acceptance evidence.

**Not a claim that every optional operation was exercised live.** The [58-operation API matrix](verification/critical-functional/api-contract-matrix.md) explicitly marks unexecuted branches NOT VERIFIED. No required workflow step is BLOCKED. The user's personal authenticated desktop session was not accessible; an authorized, previously existing fictional account was used instead. Screenshots in this directory are actual application captures, not the earlier fixture audit or conceptual mockups.

## Root causes and corrections

| Observed defect | Evidence / cause | Correction and verified outcome |
|---|---|---|
| Dashboard and academic management “Not Found” | Port 8000 was owned by PID 299536, running Uvicorn from this repository's backend without reload. Its live OpenAPI lacked `/api/v1/academics/management`, although current source registered it. The database was still at `1f65f78845a9`, without ownership columns. | Applied only the reviewed transactional ownership migration `4b72c8d901ef`, gracefully stopped that verified stale QuizAI process and started current source on the same port. Current live OpenAPI equals source; management returns 200 for both fictional teachers. |
| Selected assignment tab plus instruction to select a section | `query.data` was absent on API failure and the render fallback treated it as no selected section. A valid route parameter and failed request were conflated. | Validate section independently; render loading, contextual data error and retry, or the real resource workspace. Regression test proves a 404 message cannot become a false section-selection prompt and retry restores the form. |
| Failed statistics / misleading empty state | Statistics depended on the missing management endpoint. A failed quiz query could also fall through to an empty state. | Live endpoint restored. Failed counts say `Unavailable`, with contextual recovery controls; quiz failure has its own retry. Real empty teacher counts were 0/0/0; after graphical setup/quiz they were 1/1/1. Regression verifies failed counts are not fabricated zeros. |
| Duplicate Create quiz | Both the dashboard header and quick-action row exposed the same action. | Removed the quick-action duplicate. Header action and normal sidebar navigation remain. |
| Profile/sign-out below viewport | Sidebar navigation and account controls competed for the available fixed height. | Navigation scrolls independently; profile/sign-out stay in the sidebar footer. Both controls verified inside the viewport at nine sizes, including 1366×680. |

Failing request details: `/dashboard` (`DashboardPage`, `GettingStarted`) and `/academics/assignments` (`AcademicsPage`) initiate **GET `http://localhost:8000/api/v1/academics/management`** through `lib/client.ts`. Expected handler is `app.modules.academics.router:academic_management`, router prefix `/api/v1/academics`, API version `/api/v1`, Teacher session dependency. Writes additionally use existing Origin/CSRF checks. The route was absent from the old running application's contract, not misspelled or double-prefixed in the frontend. The historical 404 JSON body was **not separately captured before restart**; the user's visible Not Found report and recorded route absence establish that diagnosis. Do not misrepresent an inferred historical response as a recorded browser response. After correction, native browser observation recorded management GET 200 repeatedly on both accounts.

Evidence: [old running contract](verification/critical-functional/running-openapi-before.json), [current running contract](verification/critical-functional/running-openapi-after.json), [source/runtime comparison](verification/critical-functional/runtime-contract-comparison.json), [browser HTTP observations](verification/critical-functional/browser-network.json). The current contract is also compared to `app.openapi()`, rather than assuming that the on-disk schema describes the listener.

## Services and database preservation

Verified expected listeners: Vite localhost:5173 (PID 299936, repository frontend), FastAPI localhost:8000 (current transient user-service PID 338291, repository backend), existing PostgreSQL localhost:5432 and Ollama localhost:11434. Existing generation worker PID 300619 and finalization worker PID 300894 belong to this backend and processed the acceptance assessment. No unrelated service was terminated; PostgreSQL/Ollama/workers were not restarted.

The initial replacement API terminal PID 326603 completed the fresh acceptance and then ended gracefully during final verification. A subsequent tool terminal also ended. Interrupted final browser checks were rerun successfully against current source. To keep the application available independently of tool-session cleanup, the API now runs under the existing user systemd manager as transient `quizai-api.service`, with no administrator changes or boot enablement. Current startup/ready and live contract were rechecked. [Final process identities](verification/critical-functional/runtime-processes.json). Manage this API with `systemctl --user status quizai-api.service` and `systemctl --user stop quizai-api.service`; ordinary terminal startup remains supported after stopping the transient service.

The narrow migration was applied successfully under the new corrective authorization. The earlier combined broad snapshot/migration command had been rejected in the previous audit; **no full-record snapshot was executed**. Only the reviewed migration was subsequently applied. Revision chain is `690b6da5543c → 1f65f78845a9 → 4b72c8d901ef`. There remain 20 application tables. No old academic rows were claimed, deleted or backfilled. Existing NULL-owner resources retain compatible, scoped legacy visibility and remain read-only in the new management interface.

`alembic current`: **4b72c8d901ef (head)**. `alembic check`: **No new upgrade operations detected**. [Read-only database/model diagnostics](verification/critical-functional/connection-diagnostics.txt) passed. Existing private configuration, JWT secret, auth/session/CSRF mechanisms, default model, scoring and timing algorithms were preserved. No new database, SQLite, Docker, model download or Albanian investigation occurred.

## Mandatory fresh-teacher browser acceptance

One clearly labelled `QuizAI UI Dev` teacher was provisioned through `scripts.create_teacher` with its interactive hidden-password prompts. Credentials are stored only in an ignored mode-0600 local state file. No academic import, direct setup API request, SQL insert, preconfigured assignment or application mock was used. One clearly labelled student registered through the website. Their development records remain in the existing database.

| Steps | Actual operation and result | Status / evidence |
|---|---|---|
| 1–3 | Teacher login, empty dashboard, no unexpected API errors; counts 0/0/0 and seven incomplete setup steps | PASS — [fresh dashboard](verification/critical-functional/fresh-teacher-dashboard.png) |
| 4–5 | Open management; create named academic year with valid dates | PASS — [years](verification/critical-functional/years.png) |
| 6 | Create semester linked to that year | PASS — [semesters](verification/critical-functional/semesters.png) |
| 7 | Create A1 class, grade and year | PASS — [classes](verification/critical-functional/classes.png) |
| 8 | Create owned History subject | PASS — [subjects](verification/critical-functional/subjects.png) |
| 9 | Select year/semester/class/subject; create current teacher's assignment | PASS — [assignments](verification/critical-functional/assignments.png) |
| 10–11 | Return to dashboard; real server-backed counts and setup progress update | PASS — [configured dashboard](verification/critical-functional/configured-dashboard.png), [final 1/1/1](verification/critical-functional/teacher-dashboard-statistics.png) |
| 12–16 | Select new assignment; create World War II chapter and two topics; mark both complete | PASS — [curriculum](verification/critical-functional/curriculum.png) |
| 17–20 | Select new class/subject/completed topic; configure one easy English question, ten maximum points | PASS — [quiz creation](verification/critical-functional/quiz-creation.png) |
| 21 | Normal worker generated a real question with existing `qwen3.5:2b`, context 2048; first job claim completed without retry failure | PASS — [generated content](verification/critical-functional/generated-question-review.json) |
| 22–23 | Inspect factual content/options/explanation; approve and save through UI | PASS — [review](verification/critical-functional/generated-question-review.png), [factual review](verification/critical-functional/factual-review.json), [approved](verification/critical-functional/approved-question.png) |
| 24–25 | Publish future one-minute assessment; frontend-derived close exactly 60 seconds after opening; appears in My quizzes and Live assessments | PASS — [published](verification/critical-functional/published-assessment.png), [My quizzes](verification/critical-functional/my-quizzes.png), [live](verification/critical-functional/live-assessments.png) |
| 26–27 | Website student registration selects year-labelled class; teacher approves through Students | PASS — [registration](verification/critical-functional/student-registration.png), [student management](verification/critical-functional/student-management.png) |
| 28–30 | Student login, locate assessment, start, answer, refresh restores saved radio selection, confirm submission | PASS — [scheduled](verification/critical-functional/student-scheduled-assessment.png), [saved answer](verification/critical-functional/student-saved-answer.png), [confirmation](verification/critical-functional/submit-confirmation.png) |
| 31 | Early submission conceals score; ordinary finalization worker automatically finalizes at common close, without altering deadlines or forcing release | PASS — [locked score](verification/critical-functional/student-score-locked.png), [released score](verification/critical-functional/student-released-result.png) |
| 32 | Student history and teacher results show 1/1 correct, 10/10 points, 100%; teacher CSV export clicked successfully | PASS — [student history](verification/critical-functional/student-history.png), [teacher results](verification/critical-functional/teacher-results.png) |

The generated question asked which country first invaded Poland on 1 September 1939; Germany was the correct option. Content was reviewed before approval and was not replaced with a fabricated question. A one-question smoke establishes the real integration and release flow, not comprehensive educational quality for larger quizzes.

## Additional functional and browser verification

- **PASS:** Each academic tab opened by direct URL and refreshed. Years, semesters, classes and subjects were edited using only the new development teacher's own records; saved changes rendered immediately. Assignment was selectable in curriculum and quiz creation.
- **PASS:** Duplicate year returned handled 409; a semester outside its year returned handled 422. [Duplicate evidence](verification/critical-functional/handled-duplicate-year.png), [date validation](verification/critical-functional/handled-semester-validation.png). No valid acceptance submission returned 422.
- **PASS:** Students class/name filtering and enrolled student display; unnecessary pagination absent for this one-row dataset. [Filtered students](verification/critical-functional/student-filtered.png).
- **PASS:** Browser back/forward between academic tabs, active route and correct form preserved; own profile saved successfully. [Navigation](verification/critical-functional/navigation-back-forward.png), [profile](verification/critical-functional/teacher-profile.png).
- **PASS:** Student navigation to teacher management redirected to Dashboard. Deliberate student POST to year creation returned 403 `Teacher access is required.` without a write. This direct API call was a negative authorization diagnosis, not setup. [Response](verification/critical-functional/student-authorization-denial.json).
- **PASS:** Existing fictional teacher login, dashboard statistics/assessment list, all six academic tabs, and released results. The new teacher's unique private year was absent from existing-account views. No existing credentials or academic resources were edited. [Existing dashboard](verification/critical-functional/existing-account-dashboard.png), [assignments](verification/critical-functional/existing-account-assignments.png), [results](verification/critical-functional/existing-account-results.png), [read-only existing API diagnosis](verification/critical-functional/existing-account-contract.json).
- **PASS:** Actual responsive layouts at 1920×1080, 1440×900, 1366×768, **1366×680**, 1280×720, 1024×768, 768×1024, 390×844 and 320×568. Assertions check document width and profile/sign-out bounds; representative desktop/mobile screenshots were inspected. [Measurements](verification/critical-functional/actual-responsive-layout.json), [short laptop](verification/critical-functional/actual-dashboard-1366-680.png), [mobile](verification/critical-functional/actual-dashboard-390-844.png). Desktop navigation remains independently scrollable.

Native Firefox observers recorded real request method, URL, status and workflow phase, without request bodies, passwords, cookies or tokens. No unexpected 404/500 or application console error was recorded during successful acceptance. Guest `/auth/me` 401 responses were expected session discovery. Deliberate 409/422 validation and student-role 403 were expected and handled. Automation development encountered selector/wait issues and the temporary API terminal ending; those attempts were corrected and the affected stages rerun. They are not counted as successful attempts or disguised as application behavior.

## Regression and contract checks

| Check | Result |
|---|---|
| Complete backend `pytest tests/unit -q` | **PASS: 152**, zero failures/skips; one existing Starlette/httpx deprecation warning |
| Complete frontend `npm test` | **PASS: 55 tests**, 16 files, zero failures/skips |
| `npm run lint` | PASS |
| `npm run typecheck` | PASS |
| `npm run build` | PASS, production Vite bundle generated |
| Python Ruff on changed academic/auth modules, configuration script, academic unit tests and real acceptance harness | PASS |
| Source/current running OpenAPI paths | PASS, exact equality |
| Registered versioned academic CRUD paths | PASS, explicit regression test, no duplicate API prefix |
| Academic API error recovery / selected section | PASS, targeted regression |
| Dashboard unavailable statistics and retry / one primary Create action | PASS, targeted regression |
| Management validation, ownership, legacy access, creation, dropdown changes and form submission | PASS, existing and added isolated tests plus actual browser acceptance |
| Alembic revision/drift + connection/model diagnostics | PASS |

The API matrix lists all 58 registered versioned operations, their actual modular handlers, role dependencies, frontend destinations and observed status. It is a superset of teacher UI requests. Every matched route is registered; valid responses consumed by the real workflow matched the UI's expected shape. Optional branches without a live successful observation are marked **NOT VERIFIED**, rather than inferred from a route existing. Additional read-only contracts are in [API diagnostic evidence](verification/critical-functional/read-only-api-contract.json).

## Files and verification limits

P0 fixes: `frontend/src/features/academics/AcademicsPage.tsx`, `GettingStarted.tsx`, `frontend/src/features/dashboard/DashboardPage.tsx`, `frontend/src/components/shared/Workspace.tsx`, `frontend/src/index.css`. Regressions: `AcademicsPage.test.tsx`, new `DashboardPage.test.tsx`, new `backend/tests/unit/test_academic_routes.py`. Real-browser runner: `frontend/tests/browser/live_acceptance.py`. Documentation and evidence accompany them. The ownership/academic implementation already present from the preceding corrective task was activated through its reviewed migration; its models, schemas, management service/router and existing tests are described in [teacher functional audit](teacher-functional-audit.md). No unrelated backend algorithm was changed in this P0 correction.

**NOT VERIFIED live in this run:** password changes, enrollment transfer/rejection, academic archive, assignment editing, curriculum editing, question deletion/reorder, quiz cancellation and generation-job retry. The matrix distinguishes registered contracts and tested service guards from live operations. No destructive action against existing user records was taken merely to increase coverage. Firefox was used; Chrome/Safari and the user's personal desktop session were not tested. CSV endpoint returned 200 and download was triggered; external spreadsheet applications were not tested. These limits do not negate the passed required 32-step workflow, but they preclude claiming every possible branch has live coverage.

For the user's own existing session: refresh `http://localhost:5173/dashboard`, confirm real statistics and no alert; open `/academics/assignments` and confirm the selected tab has its resource interface; scroll the sidebar navigation and confirm My profile/Sign out stay available. This is a personal-session confirmation, not a prerequisite hidden behind the fictional-account result.

Normal startup uses the existing README's four commands in separate terminals: API, Vite, generation worker and finalization worker. Do not start duplicates if ports/workers are already present. API source changes require a safe restart when Uvicorn is running without `--reload`. No commit or push was performed.
