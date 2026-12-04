# Student workspace repair — 4 December 2026

## Verified result and scope

**PASS: the authorized fictional student completed the actual teacher/student approval, discovery, entry, autosave, refresh, submission and released-result workflow against FastAPI, Vite and the existing PostgreSQL database.** Separate browser contexts were used. This is verification of the student repair, not a declaration that every product-audit concern or the entire application is complete.

**The original student's enrollment remains pending and the original World War 2 assessment remains closed and unchanged.** They were not silently moved, approved or rescheduled. The new correction flow lets that student explicitly request the intended classroom, after which its authorized teacher must approve. An expired historical assessment cannot be reopened by this repair.

## 1. Confirmed root causes and relationship findings

[Existing relationship evidence](verification/student-workspace/existing-relationships.json) was collected before new fixtures using narrow PostgreSQL-enforced read-only queries. The original records are:

| Item | Actual relationship |
|---|---|
| Assessment | `f9e5d8cb-d1fb-4305-becc-61aacde66bcf`, **World War 2**, closed |
| Assessment teacher | `4a72c0d3-789f-4f75-ad5f-65555fbdf73b` |
| Assessment classroom | `1e738601-bdd4-4b03-88b3-790b7d78ab23`, **A1** |
| Academic year / semester | `1f58a85c-a5f2-41a9-b222-3a822ed87cbe` / `87409b6b-46a8-4db0-b163-baae56a89ec7` |
| Subject | `2cd85100-c7d0-4301-a1fe-0eb5265e7bb6`, **History** |
| Active teaching assignment | `983ccb4f-bbba-4ac4-b069-ce74a356d833` |
| Opening / closing | 2026-12-04 09:55:29.234290 UTC / 10:15:29.234290 UTC |
| Its approved enrollment / attempt counts | **0 / 0** |
| Original student / enrollment | `ee6dc02e-be66-4efc-8749-2ad11dfe1462` / `60990dd7-7884-4f15-be2b-bd75314deb97` |
| Actual pending classroom | `588b113f-583d-4acd-b255-6b0b9a88a348`, another **A1**, in the older development year and another teacher's assignment scope |

The database stores different class IDs despite matching names. The original class list included pending enrollments, whereas subject and quiz discovery correctly required approved enrollment. Thus **one class / zero subjects / zero quizzes was an accurate consequence of pending membership**, not proof of a failed History join. The teacher managing the newer A1 could not see a request for the older teacher's class. The [product audit](product-audit.md) established that the pending request predates the newer class; this is not attributed to user error.

The functional defects were missing classroom/approver context and pending-request recovery, separately cached reads with no coordinated five-second refresh, UI actions not reflecting authoritative schedule/attempt state, and insufficient error distinctions. Attempt creation could also return an existing in-progress attempt before checking current eligibility/time. The student dashboard's old layout and subject filtering did not provide a clear available/upcoming/submitted/history journey.

After repair, the actual new queries were first run read-only for the four existing students: approved students derived History and their authorized published assessments/results, while the original pending student remained pending with zero subjects. No registration/approval was fabricated to make that diagnosis pass.

[Before/after preservation and final states](verification/student-workspace/preservation-and-final-state.json) confirms exact equality of the inspected original quiz/enrollment records and unchanged Alembic revision **4b72c8d901ef**. No schema migration, database reset, deletion, original credential change, period/class/subject/assignment edit or AI pipeline change occurred.

## 2. Backend and integration changes

### Shared eligibility and lifecycle

`quizzes/eligibility.py` centralizes the active academic assignment predicate, approved classroom roster, server-time window, lifecycle and participation decision. Student discovery/detail/actions, attempt entry/resumption/answer writes and teacher roster counts use these rules. Active student accounts and valid active class/year/semester/subject/assignment relationships are respected. Equality is by IDs, never by “A1” or “History” text.

- Drafts are excluded from listing/detail and rejected on entry.
- Upcoming published quizzes are visible but cannot be entered.
- Opening is inclusive and common closing is exclusive, using aware server timestamps.
- In-progress eligible attempts can resume with their existing ID/deadline; submitted/finalized attempts are retrieved idempotently rather than duplicated.
- Expired/cancelled assessments reject new participation. Answers also recheck current approved membership and the unchanged write/deadline guard.
- Historical owned attempts remain readable without granting new classroom participation.
- Teacher monitor counts the same eligible roster, adds pending-request count and accepting-entry/lifecycle fields, and links to its classroom's existing enrollment view. Historical reporting/scoring remains unchanged.

### Aggregate student response

New student-only `GET /api/v1/student/workspace` returns a typed aggregate containing server time, configured school timezone, enrollment/class/year/teacher context, actual authorized subjects, published assessment cards/actions, recent released results, current counts and pagination. There is one dashboard HTTP request per five-second interval rather than independently drifting enrollment/subject/quiz reads. It is not a claim of a new database isolation level or a concurrency/load benchmark.

Existing `GET /student/quizzes` keeps its array shape and original identity/timing fields, with added labels, duration, lifecycle and access flags. New `GET /student/quizzes/{quiz_id}` supplies authorized published metadata; questions are obtained through an owned attempt. The list supports offset/limit, prioritizes currently open then upcoming assessments, and reports pagination in the aggregate. The dashboard offers paging without a default subject filter. Subject discovery derives from approved membership and the same valid teaching assignments; no manual subject registration was added.

### Explicit enrollment correction

New student-only `POST /api/v1/student/enrollment-request` accepts only `class_id`, with normal JWT-cookie, Origin and CSRF checks. A deliberate correction withdraws the student's **pending** old row, preserves its history/ended time, audits the action and creates a new **pending** request. Same-class requests are idempotent. Approved membership cannot be self-transferred. No student ID or approval flag can be injected into the payload.

Registration and correction share available-class validation. The teacher's existing scope/decision rules remain intact; its directory now polls every five seconds while visible. A rejected student can explicitly request the correct classroom again. Cross-teacher visibility was not broadened and no automatic approval was introduced.

### Results and privacy

Attempt detail continues to whitelist student question/option fields, never correctness or explanations before release. Result score and newly returned feedback are guarded by ownership, common close, closed status and successful release. Recent results include only released rows for the current student. Decimal scoring, finalization worker and published-content guards were not changed.

## 3. Student frontend changes

`StudentDashboard` replaces the student branch at the dashboard boundary; the teacher dashboard presentation is preserved. It provides classroom/status/teacher context, available quizzes, upcoming quizzes, actual subjects, recent results and submitted/previous quizzes. Open actionable quizzes render before the academic overview. Every card gets title, subject, class, question count, duration, opening/closing, state and permitted action from the backend; remaining time uses the server-based monotonic countdown. The configured school timezone is used for display, not the browser timezone to decide access.

The workspace key includes authenticated user ID and page. Existing login/logout/session-expiry cache clearing remains. Polling is five seconds, stops with the observer/page, does not run unnecessarily in the background, and refetches on focus/reconnection. Runtime response validation rejects malformed payloads; server failures, invalid responses and connection problems do not become empty arrays or zero counters. Stale data is identified explicitly and entry is paused when offline. Known-offline queries are correctly described as paused, not falsely reported as server failures. Classroom choices are also validated.

The participation test exposed a transient controlled-radio selection reverting while a save was pending. A local pending selection now updates immediately, remains explicitly “Saving…”, and clears to server state on settlement; failure refetches/rolls back rather than pretending persistence. Submission stays disabled during save. The actual refresh test confirms the saved answer is restored from PostgreSQL. Cancelled attempt UI is locked and does not poll indefinitely for a result that will not release.

## 4. Actual browser verification

Full participation used **Chromium 159.0.8154.6**, separate teacher/student/unauthorized contexts and actual HTTP/SQL/workers. The teacher browser used Europe/Belgrade and the student America/New_York. No route interception, fabricated response, hardcoded production subject/card, direct enrollment approval or accelerated deadline was used.

One new clearly labelled student registered through the UI. Existing fictional teacher, A1, History and completed curriculum were reused. Only necessary new draft/question fixtures were prepared from a previously reviewed fictional question; this is not a new Ollama generation/quality test. Enrollment correction/rejection/reapplication/approval all occurred through the graphical interface.

| Major workflow | Status | Actual evidence |
|---|---|---|
| Existing World War 2 / pending relationship trace | **PASS** | Read-only IDs, scopes, schedule and counts; preservation file |
| Separate authenticated teacher/student sessions | **PASS** | Browser contexts; distinct actual IDs/roles in API replay |
| Wrong teacher cannot approve another classroom's request | **PASS** | Deliberate 404; actual user scope preserved |
| Explicit pending correction, with old history retained | **PASS** | Student GUI action, new pending row; no automatic approval |
| Authorized teacher discovers pending request without a search/filter | **PASS** | Existing Students UI and polling |
| Teacher rejection, student reapplication, teacher approval | **PASS** | Actual buttons and persisted statuses |
| Approval automatically reveals A1 and History | **PASS** | **4.137 seconds**, no student reload/sign-out |
| Draft privacy | **PASS** | Known draft detail 404; absent from discovery |
| Actual review and future publication | **PASS** | Teacher GUI approval and publish; persisted schedule |
| Automatic upcoming discovery | **PASS** | Student dashboard remained open; no subject search/filter |
| Open entry, server UTC conversion and late deadline | **PASS** | Open 13:45 UTC; entered 13:45:08.891718; deadline remained **13:47 UTC**, only **111.108282 seconds** remained in a two-minute quiz |
| Answer save, refresh restoration, repeat entry | **PASS** | Actual PUT 200; refreshed radio restored; same attempt ID returned |
| Submit, answer lock, hidden score/feedback | **PASS** | UI confirmation; locked-result response before deadline; rejected post-submit answer write |
| Automatic finalization and released feedback | **PASS** | Existing worker released **10.00/10.00, 100.00%**, at **13:47:01.092415 UTC** |
| Recent results and academic history | **PASS** | Actual dashboard/result table and feedback link |
| Unauthorized classroom discovery/detail/entry/attempt read | **PASS** | Other approved-class actor excluded/404; no unauthorized attempt |
| Teacher released participation report | **PASS** | Actual closed-quiz report |
| Offline/reconnect without full reload | **PASS** | Real Chromium network-offline emulation; retained labelled data, paused entry, refreshed on reconnect |
| Firefox dashboard and academic history | **PASS** | Installed Firefox read-only follow-up; not a second full participation run |
| Cancelled state, malformed API/HTTP-500 handling | **PASS (regression tests)** | No newly cancelled historical assessment or fake live HTTP response was introduced |
| Original real-account browser approval/participation | **NOT VERIFIED** | Credentials/session not accessed; original pending row intentionally unchanged; original quiz already expired |
| Two simultaneous authorized participants / large-scale pagination / mid-attempt transfer | **NOT VERIFIED live** | Shared query/guards and targeted tests cover policy; no load/concurrency claim |

The first two one-minute verification windows expired during investigation of the selection/check timing. Their schedules were not edited, and the normal worker finalized their saved answers. A third, clearly labelled two-minute assessment completed the full submission/privacy/release scenario. Registration select-label automation and API client setup issues were corrected; failed attempts are not counted as successful full runs. Final card prioritization/cancellation/error refinements have regression coverage and read-only browser follow-up; the active workflow capture predates the final section ordering.

### Browser and API evidence

- [All live workflow checks](verification/student-workspace/browser-results.json), [24 live API assertions and identities](verification/student-workspace/api-contract-results.json), [final browser follow-up](verification/student-workspace/follow-up-results.json).
- [Pending context](verification/student-workspace/pending-class-context.png), [teacher request](verification/student-workspace/teacher-pending-request.png), [approved History](verification/student-workspace/approved-history-dashboard.png).
- [Upcoming](verification/student-workspace/upcoming-discovered.png), [active](verification/student-workspace/active-discovered.png), [saved answer after refresh](verification/student-workspace/saved-answer-restored.png).
- [Locked submission](verification/student-workspace/submitted-score-locked.png), [released feedback](verification/student-workspace/released-feedback.png), [academic history](verification/student-workspace/academic-history.png), [teacher report](verification/student-workspace/teacher-final-report.png).
- [Offline](verification/student-workspace/offline-honest-stale-state.png), [reconnected](verification/student-workspace/reconnected-workspace.png), [mobile](verification/student-workspace/mobile-student-dashboard.png), [Firefox](verification/student-workspace/firefox-student-dashboard.png).
- Sanitized responses: [pending](verification/student-workspace/pending-response.json), [approved](verification/student-workspace/approved-response.json), [upcoming](verification/student-workspace/upcoming-response.json), [active](verification/student-workspace/active-response.json), [owned attempt](verification/student-workspace/attempt-entry.json), [locked result](verification/student-workspace/locked-result.json), [released result](verification/student-workspace/released-result.json).
- [Browser request/status log](verification/student-workspace/browser-network.json), [console follow-up](verification/student-workspace/console-follow-up.json). No page exceptions or unexpected 404/500 were recorded during successful UI workflows. Guest `/auth/me` 401 responses are expected; negative API checks explicitly expect 403/404/409/422. Follow-up console resource errors are the expected guest 401 checks, not hidden application exceptions. Tokens/passwords/headers are not recorded.

## 5. Endpoints verified

The actual browser/replay exercised: auth register/login/me; public class choices; academic context/classes/subjects; teacher management/directory/decision; student workspace/list/detail/enrollment-request; teacher question approval/publish/monitor/report; attempt start/detail/answer/submit/result; results list/summary/history. See the replay artifact for exact methods, paths, actors and expected statuses.

The 24-case replay additionally verifies student-only role rejection for a teacher, valid/invalid pagination, three distinct authenticated identities, a matching-class student with no attempt being rejected after close, idempotent finalized-attempt retrieval, no self-transfer of approved membership, rejection of injected student identity and ownership denial for another student's attempt. It only performs reads, idempotent retrieval or deliberately rejected mutations after the final common deadline.

## 6. Regression checks and build

| Check | Actual final result |
|---|---|
| Full backend unit suite | **193 passed**, zero failures/skips; one existing Starlette/httpx deprecation warning |
| Full frontend suite | **74 passed**, 19 files, zero failures/skips |
| Frontend lint / TypeScript | PASS |
| Production build | PASS; non-failing warning: initial bundle is about **504 kB** minified, slightly above Vite's 500 kB heuristic. No unrelated bundling refactor was added. |
| Python Ruff on changed backend and verification tools | PASS |
| Live API replay | **24 passed** |
| Current schema/migration | No migration added; original revision preserved |

Added backend tests cover published/approved discovery predicates, pending teacher visibility, subject assignment filtering, active-account roster, clock/timezone boundaries, upcoming/open/expired/cancelled policy, new/duplicate/resumed attempts and shared deadlines, unauthorized/draft entry denial, explicit pending history preservation, idempotent request, approved-transfer denial and student-only API roles. Frontend tests cover pending identity/status, no false zero/error fallback, invalid JSON/schema/catalog responses, 500-message handling, active/upcoming actions and priority, user-scoped caching, five-second refresh/unmount/focus/reconnect settings, offline state, immediate save selection, failed-save rollback and cancelled lock state.

Existing assertions were retained. Workspace's existing navigation test received the actual new response fixture and waits for asynchronous student data. No separate test database, SQLite or destructive integration fixture was used. [Backend output](verification/student-workspace/backend-unit-results.txt), [frontend output](verification/student-workspace/frontend-unit-results.txt), [build output](verification/student-workspace/production-build.txt).

## 7. Files changed

**Backend:** `academics/router.py`; new `academics/student_enrollment.py`; `attempts/router.py`, `attempts/service.py`; new `attempts/workspace.py`, `attempts/workspace_schemas.py`; `auth/dependencies.py`, `auth/router.py`, `auth/service.py`; new `quizzes/eligibility.py`; `results/router.py`. All paths are under `backend/app/modules/`. New `backend/tests/unit/test_student_workspace.py`.

**Frontend:** dashboard boundary `DashboardPage.tsx`; new `StudentDashboard.tsx`, `student.ts`, `StudentDashboard.test.tsx`; `AttemptPage.tsx` and new `AttemptPage.test.tsx`; existing `StudentsPage.tsx` polling; `ReviewQuizPage.tsx` pending-roster link; `lib/dates.ts`; scoped `index.css`; updated `Workspace.test.tsx`; new test-only `test-fixtures/studentWorkspace.ts`.

**Verification/documentation:** `frontend/tests/browser/{prepare_student_repair,student_workspace_acceptance,student_workspace_api,student_workspace_smoke}.py`, this report/evidence, `docs/openapi.json`, `docs/api.md`, README. Existing `docs/product-audit.md` was preserved. No package dependency, worker, model, schema or startup-service change was introduced.

## 8. Handoff and remaining limits

For the original account, sign in, inspect **My classroom**, and explicitly choose **Choose or correct my classroom** if the pending year/teacher is the older association. Select the intended A1/year, confirm the pending change, and have that classroom's authorized teacher approve it. The dashboard then refreshes within the normal five-second interval. The expired original World War 2 assessment stays closed; participation requires a valid currently open/newly published assessment, not a schedule rewrite.

The broader ownership/admin/multi-class decisions in the product audit remain outside this repair. Approved cross-teacher transfer remains restricted; this is not a new administrator system. Actual backend-crash recovery, screen-reader auditing, physical mobile devices and a two-authorized-student concurrent run were not claimed tested. Firefox received dashboard/history follow-up only; the complete workflow was Chromium.

Private fictional verification state is ignored and mode 0600. Browser/contract programs are saved for reruns. The API replay requires the test schedule to have naturally closed. Full publication acceptance requires a fresh draft prepared explicitly with `prepare_student_repair.py --new-assessment`; it never silently extends a published window. These tools do not automatically start background servers. Original generation/finalization workers, PostgreSQL and Ollama were left unchanged.

Server teardown and final port evidence are recorded in `verification/student-workspace/server-teardown.json`. No commit or push was performed. The application as a whole is not declared complete.
