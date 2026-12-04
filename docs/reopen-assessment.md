# Reopen Assessment implementation and verification

Date: 2026-12-04. This report covers the reopening feature; it does not declare the overall application complete. Existing uncommitted student-workspace work was preserved.

## Behavior

The owning teacher can open a closed assessment and select **Reopen assessment**. A native confirmation dialog shows the title, classroom, subject, approved question count and school timezone. Immediate opening is selected by default, with the original duration. The teacher may select a future date and minute-only 24-hour time instead. Closing time is calculated automatically; invalid scheduling or a missing acknowledgement disables confirmation with a reason. Cancel does not publish.

Previously released answers may already be known. The teacher must acknowledge this before confirming. Repeats default to **practice**, excluded from academic point totals. A separate unchecked checkbox explicitly opts into additional academic credit. Maximum points and deterministic scoring remain unchanged: a practice result still shows its score, but `/results/summary` does not add it to academic totals. Results tables, exports, student cards and teacher details identify repeats and credit status. Existing records retain their prior credit behavior.

The successful operation navigates to the new assessment. It displays opening/closing time in the configured school timezone, eligible/not-started counts, participating/submitted/finalized counts, and individual attempt states. The original assessment/report remains linked and accessible separately.

## Architecture and preservation

Inspected Quiz/Question/QuestionOption/QuizTopic models, assessment service/router, enrollment authorization, student eligibility and polling, results aggregation, and the deterministic finalization worker before implementation.

`POST /api/v1/quizzes/{source_id}/reopen` uses existing teacher authentication, cookie/CSRF protection and ownership checks. The application represents finalized assessments as `Quiz.status = closed`; there is no separate `finalized` quiz status. `finalizing` is intentionally ineligible until finalization completes.

The transaction creates an independent Quiz linked through `source_quiz_id`, then copies title, description, assignment/class/subject/year/semester, difficulty/language, maximum points, curriculum snapshots, approved questions, explanations and answer options/correctness. Questions/options receive fresh identifiers. No attempts/results are copied. Existing publish validation and the backend clock determine the new schedule. No source content, deadline, attempt, answer or result is updated.

A stable client `request_id`, source row lock and database unique constraint prevent repeated clicks, sequential retries and simultaneous identical requests from creating duplicate sessions. Reusing a key with changed duration, scheduling or credit settings returns 409. Ownership is checked before returning any existing session. A later intentional reopening uses a new request key.

Alembic migration `8c12b7e940af` adds nullable source/request UUIDs and a credit flag defaulting true for existing records, with a restrictive source foreign key, index and unique request constraint. Applied successfully to local PostgreSQL; no reset or destructive migration was performed. The current schema head is `8c12b7e940af`.

Student discovery reuses the existing five-second foreground polling, shared eligibility policy and server lifecycle. Approved students can create a fresh attempt for the copy even after submitting the source. Pending, rejected and unrelated students retain the existing exclusion. Each session retains the common deadline and independent one-attempt restriction. JWT handling, approval policy, scoring algorithm and worker code were not changed.

## Actual browser acceptance

Evidence: [Chromium run and network statuses](verification/reopen-assessment/results.json), [follow-up browser results](verification/reopen-assessment/followup-results.json), [created schedules](verification/reopen-assessment/created-assessments.json).

Used the designated development source **QuizAI Student Repair Dev 9697a317 — World War 2 (verification 3)**, ID `a468fb11-fa0f-40c3-9363-741e807276ca`, containing **one approved question**. All existing questions for this source were verified. The real user's World War 2 assessment was inspected read-only, not reopened under another identity or modified through a bypass.

1. Signed into separate teacher, original-participant student, new pending test student and unrelated-student browser contexts.
2. Registered one labelled development student in the existing development A1 classroom using the real UI. Verified pending state exposed no History/assessment eligibility and denied entry.
3. Followed the source assessment's enrollment review link, found that development student's request and approved it through the teacher UI. History appeared automatically in the open student dashboard.
4. Opened the reopening dialog, kept immediate mode, selected 20 minutes, acknowledged reused answers and confirmed. No generation or second question approval occurred.
5. The teacher navigated to independent assessment `e3a526e9-ec4f-44cc-90b2-77934a48d11f`, opening `2026-12-04T15:58:46.637602Z`, closing `2026-12-04T16:18:46.637602Z`. Exact 20-minute duration and server-authoritative opening/publication equality passed.
6. Without refresh/logout, the original participant's open dashboard discovered the new assessment and enabled Enter quiz. Its new attempt `90fa5c73-1f2b-44f0-aa88-767672bf4b56` differed from the original attempt. The copied question/options were available, an answer was saved and the assessment submitted through the UI.
7. A follow-up also entered, answered and submitted the same 20-minute session as the newly approved development student. Teacher monitoring displayed both submitted attempts separately.
8. The new result stayed locked before its new deadline. Source details, scope/questions, schedule, released report and the original participant's released result compared identical before/after.
9. Created and verified a separate future one-minute schedule using the real API; its deadline remained unchanged and the ordinary worker closed it.
10. Native Firefox opened the real reopening dialog and scheduling controls. This was a dialog check, not a second full Firefox participation run.

Screenshots: [approval review](verification/reopen-assessment/pending-request-review.png), [confirmation](verification/reopen-assessment/reopen-confirmation.png), [automatic student discovery](verification/reopen-assessment/student-automatic-discovery.png), [newly approved student submission](verification/reopen-assessment/newly-approved-student-submitted.png), [final teacher monitoring](verification/reopen-assessment/final-teacher-monitor.png), [practice history](verification/reopen-assessment/practice-history.png), [Firefox dialog](verification/reopen-assessment/firefox-reopen-dialog.png).

The initial confirmation screenshot predates the final small school-timezone text/count refinements; final teacher/Firefox screenshots and the final test/build run cover those refinements.

## Live API regression and Ollama independence

[Saved API evidence](verification/reopen-assessment/api-results.json): **9 invariants passed across 51 actual HTTP requests**, including polling for ordinary finalization. [Replay program](../frontend/tests/browser/reopen_api_verification.py).

The verification API was restarted with a temporary process-only `OLLAMA_BASE_URL=http://127.0.0.1:1`. Its actual `/ai/status` reported Ollama unavailable. No `.env` was changed and the real Ollama service was not stopped. Two authenticated clients simultaneously sent one reopening request: both received the same new assessment ID, with no generation job.

A different authenticated development teacher received 404 for the source. A student actor received 403. Active-source reopening and conflicting retries returned 409; a past opening returned 422. A second clearly labelled development student was registered and deliberately left pending; the reopened assessment was absent from discovery and its detail/entry returned 404.

The independent one-minute practice copy accepted and saved the existing participant's answers, submitted, kept results locked until the deadline, and was closed/scored/released by the **existing normal finalization worker**. No clock manipulation, forced closure or manual result writes occurred. Its result appeared as a distinguishable practice repeat. Academic summary before/after was identical. Original assessment/result remained identical, and the copy had no generation jobs.

Three development copies were created in total: the required immediate 20-minute session, a future one-minute session, and the concurrent-retry/offline one-minute session. Test records are retained for review; no history was deleted or reset. The 20-minute copy's own natural post-deadline release was **not awaited**; early submission and locked results were verified, and natural finalization/release was verified on the independent one-minute copy instead.

## Real enrollment observation

[Read-only preservation evidence](verification/reopen-assessment/preservation-and-sessions.json) confirms the real World War 2 assessment's identity, schedule, ownership, assignment and attempt count still match the saved prior-task baseline.

The older baseline's **enrollment** snapshot is stale: original enrollment `60990dd7-7884-4f15-be2b-bd75314deb97` is now withdrawn, updated at `2026-12-04T15:47:48Z`. A separate pending request `d8d9d405-8196-405f-9aa6-ebe31a92a838` exists in the intended current A1 classroom, created at that same time, before the live reopening acceptance run. This report does not claim that older pending-row snapshot remained identical. No real enrollment was changed or approved by these verification scripts. The real classroom request still requires its authorized teacher's decision; approval was demonstrated with designated development accounts.

## Automated checks

| Check | Actual result |
|---|---|
| Backend `pytest tests/unit -q` | **209 passed**, 0 failures/skips; existing Starlette/httpx deprecation warning |
| Frontend `npm test` | **77 passed across 20 files**, 0 failures/skips |
| Backend Ruff on changed/new Python | Passed |
| Frontend `npm run lint` | Passed |
| Frontend `npm run typecheck` | Passed |
| Frontend `npm run build` | Passed; existing-style non-fatal bundle-size warning (initial JS about 507 kB versus 500 kB heuristic) |
| `git diff --check` | Passed |
| Chromium full participation | Passed, actual application/API/PostgreSQL; no route interception/mocked application responses |
| Firefox native dialog | Passed |
| Concurrent retry/offline/independent finalization API run | Passed |

New backend unit coverage verifies closed versus finalized sources, copied approved content, no copied Attempt/Result/GenerationJob, incompatible states, unauthorized ownership, idempotent/conflicting retries, acknowledgement/input validation and timezone/midnight duration calculation. Existing regression tests cover authoritative immediate publishing, student eligibility, pending exclusion, shared deadlines, result privacy, scoring and worker finalization. New frontend tests cover defaults, acknowledgement/cancellation, practice default, retry identity/navigation and active-source button exclusion.

Initial harness issues (closed jsdom dialog stubs, absent jest-dom matchers, httpx context-manager reuse, and sandbox-local networking stalls) were corrected before the successful final runs. The first read-only preservation query also exposed the stale enrollment baseline and an incorrect helper-only table name; both were corrected and the differing enrollment was explicitly recorded. No fabricated passes or database changes were used to resolve these checks.

## Files changed for this feature

Backend:

- `backend/alembic/versions/8c12b7e940af_reopened_assessments.py` — additive migration (new).
- `backend/app/modules/quizzes/{models,schemas,service,router}.py` — source/credit/idempotency metadata, input contract, authorized clone/publish operation, detail labels/timezone.
- `backend/app/modules/results/{router,export}.py` — repeat/credit markers and practice exclusion from aggregate academic totals.
- `backend/app/modules/attempts/{workspace,workspace_schemas}.py` — repeat metadata in existing student response.
- `backend/tests/unit/test_reopening.py` — reopening regressions (new).
- `backend/tests/unit/test_student_workspace.py` — existing fixture supplies the new metadata.

Frontend:

- `frontend/src/features/quizzes/ReopenAssessment.tsx` and `.test.tsx` — dialog/action and regression tests (new).
- `frontend/src/features/quizzes/{ReviewQuizPage,ScheduleForm}.tsx` and `types.ts` — action placement, original link/credit label, explicit monitor counts, configurable school timezone, reused duration/default/button options.
- `frontend/src/features/dashboard/{StudentDashboard.tsx,student.ts}` — repeat/credit labels and validation of additive metadata.
- `frontend/src/features/results/ResultsPage.tsx` — repeat/credit label in academic history.
- `frontend/tests/browser/reopen_{acceptance,api_verification,followup,preservation}.py` — saved actual verification (new).

Documentation: `docs/api.md`, `docs/openapi.json`, this report and `docs/verification/reopen-assessment/`. No files deleted, no new package dependencies, infrastructure, worker/scoring/model-transport edits, or unrelated redesign. Private verification credentials remain only in ignored mode-0600 files and are absent from evidence.

## Startup and remaining limits

Use the existing foreground startup commands after this handoff; Ctrl+C retains its existing lifecycle. The temporary unreachable-Ollama override exists only in the stopped verification process. No service or automatic restart was created. Final API/Vite port state and independently running workers are recorded in [server teardown](verification/reopen-assessment/server-teardown.json).

No real user's login/session or real student approval was used. Full Firefox submission, maximum-size 30-question copying in a live browser, large-class/load testing and cross-process multi-server retry stress were not performed. Two simultaneous real authenticated requests were verified. Existing active-assignment requirements still apply; reopening retains the original academic/class/assignment identity and does not transfer it to another year or classroom.
