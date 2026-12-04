# Classroom, assessment distribution and student results repair

Date: 2026-12-04. Scope: PostgreSQL/FastAPI/React classroom membership, distribution, release, review and history. Existing uncommitted work was preserved. This report does not declare the entire application complete.

## Confirmed root causes

### Duplicate A1 presentation

The initial read-only PostgreSQL inspection found **zero duplicate current memberships per student/year** and **zero duplicate normalized class names within one academic year**. There were three distinct A1 records in three different academic contexts:

| Classroom ID | Academic year/context |
|---|---|
| `1e738601-bdd4-4b03-88b3-790b7d78ab23` | 2026-2027 |
| `588b113f-583d-4acd-b255-6b0b9a88a348` | QuizAI Development 4983af69 |
| `f8de9d3f-31d9-49bb-8e8f-bc3b53f17568` | QuizAI UI Dev 34aa2ca2 2026-27 |

The actual affected development student's `/academics/classes` response returned the latter two **different classroom IDs**, not two copies of one ID. The first was referenced by a withdrawn enrollment; the second was the approved current classroom. That endpoint selected every classroom ever referenced by an enrollment, regardless of status. Selectors using it showed both simply as A1, without the year. The workspace/context also mixed enrollment-request history with current membership data.

This was a backend read-model/presentation defect, **not** a subject join multiplying current memberships, React Query account contamination, registration duplication or reopening inserting enrollments. PostgreSQL's existing partial unique index already prevented more than one pending/approved enrollment globally. That global rule was itself too restrictive for legitimate memberships across different academic years.

Evidence: [database before](verification/classroom-results/database-before.json), [actual API before](verification/classroom-results/api-before.json), [browser network before](verification/classroom-results/network-before.json), [history before](verification/classroom-results/history-before.png). The final [API after](verification/classroom-results/api-after.json) returns exactly **one** current classroom for the same student. No classroom/history row was deleted or merged.

### Missing grades and educational review

The original backend already calculated deterministic grades and preserved deadline-based release. The captured existing result was **released, 10.00/10.00, 100.00%**. This disproves a blanket claim that scoring never ran.

However, release was hard-wired to closed assessments. Submission did not support individual immediate scoring/release. The student history listed released rows only, omitted waiting submissions, and had no per-row review action. The attempt's released view showed a score and explanation snippets, but did not render all options, the selected/correct answers, outcomes or question points. The result response lacked the selections/options needed for that complete review. Thus waiting was partly the intentional historical policy, while incomplete post-release navigation/review was a confirmed defect.

### Assessment distribution

No individual student selector or per-assessment enrollment creation was found. Existing quizzes already belonged to a class/subject/assignment, and approved classroom members were discovered dynamically. The confusing element was the combined **Class & subject** assignment selector, with the client sending a technical `assignment_id`.

The correction makes classroom and subject explicit and derives the authorized assignment on the server. It preserves dynamic distribution; it does not introduce a student-target list or a second enrollment system.

### Transaction visibility defect discovered during live verification

A real login succeeded with 200, followed immediately by a dashboard request receiving 401. The installed FastAPI's default request-scoped yielded dependency finalized the database transaction **after sending the response**. A browser could use its new cookie before the AuthSession commit became visible. The same ordering could make successful writes/results appear missing immediately after a response, and could acknowledge a write before a commit failure.

Every database dependency now explicitly uses `scope="function"`, committing before the response/cookies are sent. JWT, CSRF, role and ownership rules remain unchanged. Regression tests verify every included router uses the scope and that a commit failure produces 503 rather than a false success. The final real replay performed three fresh logins followed by immediate workspace reads with no delay/retry; all passed.

## Database corrections and safety

Alembic **`9d34ac7102be`**, following `8c12b7e940af`, was applied successfully:

- Adds `Enrollment.academic_year_id`, backfilled from the actual classroom relationship, with a composite restrictive foreign key to `(class_id, academic_year_id)`.
- Replaces global current-student uniqueness with a partial unique `(student_id, academic_year_id)` index for pending/approved memberships. This also prevents two current memberships in the same classroom, because the class/year relationship is constrained.
- Adds unique normalized classroom identity `(academic_year_id, lower(trim(name)))`.
- Adds `Quiz.release_mode`, constrained to `after_close` or `immediate`, defaulting to `after_close` for every existing assessment.

Existing class/year, teaching-assignment, attempt/student, answer/question and result/attempt uniqueness remains in force. Enrollment request changes continue to lock the student and current record. Request correction is scoped to the target year; an approved same-year classroom requires authorized teacher transfer. Registration, transfer and request services persist the actual classroom year.

Historical rejected, withdrawn and transferred rows are intentionally retained, including repeated requests for the same classroom. Current membership responses do not treat those rows as additional current classrooms. Legitimate other academic years remain separate and are labelled in the workspace.

No destructive reconciliation was necessary: the database had no conflicting current rows. The migration aborts rather than merging/deleting if normalized classroom identities conflict on another installation. Such a conflict requires an explicit review of IDs, years, teachers, enrollments, attempts and results before any separately authorized reconciliation. No database reset, historical reassignment or destructive repair was performed.

## Backend corrections

- Student classes/context/workspace distinguish current memberships from old requests. Classroom labels include academic year; authorized subject queries remain distinct by actual class/subject identity.
- Discovery and roster policy use approved enrollment, the exact class/year and a valid active subject/teaching assignment. Historical attempts remain accessible to their owners. Late-approved students receive the unchanged common deadline.
- Normal quiz input accepts `class_id`, `subject_id` and, when needed, `semester_id`. It derives exactly one active assignment belonging to the teacher. Invalid/ambiguous combinations return 422. Legacy assignment input remains supported separately for compatibility; student lists are rejected by the request schema.
- New assessments default to delayed release. Immediate mode requires explicit teacher selection and displays the answer-sharing warning. Reopening copies the original release mode, classroom, subject, approved content and curriculum into an independent session, without enrollment writes or AI generation.
- A shared deterministic scorer persists one Result per attempt. Manual submission locks the attempt before immediate calculation/release. Decimal arithmetic and ROUND_HALF_UP preserve equal-points-per-question scoring. Unanswered questions receive zero; no negative marking, speed bonus or school-grade scale was added.
- Submission and finalization retain the Quiz-then-Attempt lock order. The worker skips existing results, finalizes unfinished attempts at the common deadline, and preserves already released immediate grades. The database unique result key provides another protection against duplicate results.
- Released result selection is shared by results lists, totals and the student workspace. Delayed answers/explanations/scores remain protected until closure and successful finalization.
- The result endpoint now returns title, classroom, subject, completion time, totals/counts and every published question's options, selected/correct IDs, outcome, equal-share points and stored explanation. Review uses the same deadline-valid answers as scoring. Only the owning student or owning assessment teacher may retrieve it.
- New student-only `/student/history` includes submitted/finalized attempts before and after release. Waiting rows omit score/percentage fields. Teacher list/report/export and student review use the same Result rows. Practice repeats remain excluded from aggregate academic points.

Question shares are displayed to four decimal places; the aggregate score is rounded once to two decimal places. The UI explains this, rather than independently recalculating a conflicting grade.

## Frontend corrections

- Classroom and subject are separate named selectors, with year/grade and optional teaching-period labels; no individual student picker or assignment-identifier label.
- Creation includes explicit result-release mode and the immediate-answer-sharing warning. Scheduling/duration remains the existing post-review step so unapproved questions cannot be published.
- Student subjects are grouped beneath their canonical classroom/year. Classroom/subject/eligible-assessment counts come from backend responses. Other academic years are shown separately.
- Dedicated **`/attempts/:id/results`** displays a waiting state or the full released review. Submission redirects there. Waiting results poll automatically; released results stop polling. Refresh and a new login retain access.
- Correct/incorrect answers use green/red indicators **and explicit text**, with the selected answer, correct answer, unanswered status, points and educational explanation. Desktop and 390-pixel mobile layouts were actually checked.
- Academic history includes completed waiting and released assessments, classroom/subject, completion date, release status, available points/percentage and **View results**. Repeat/practice markers remain visible.
- Teacher immediate reports poll before closure, and assessment detail polling observes finalization. Teacher grade links use the same authoritative result review.
- Result responses receive runtime schema validation. Cold errors show an error/retry rather than an empty history or invented zero grade. Submission invalidates attempt/result/history/workspace caches. Result/history keys include account identity; existing authentication cache clearing remains in place.

## Actual application acceptance

Used five separate Chromium contexts: the existing designated development teacher and four newly registered fictional students. Reused the existing development A1/History/curriculum, created B1 and a Mathematics teaching assignment through authorized APIs, and registered/approved students through the real UI. No real student enrollment was approved or modified.

Three existing approved development questions were copied as **unapproved fixtures only onto new GUI-created drafts**; the teacher reviewed/approved/published them through the actual UI. No new questions/explanations were generated and no hardcoded questions/grades were added to production code. The API ran with temporary process-only `OLLAMA_BASE_URL=http://127.0.0.1:1`; `/ai/status` actually reported unavailable. The real Ollama service/model and `.env` configuration were untouched.

| Acceptance scenario | Result | Actual evidence |
|---|---|---|
| **A — Classroom membership** | **PASS** | Four registrations: two approved A1, one approved B1, one initially pending A1. One canonical membership each. Adding Mathematics preserved one A1 membership, with two authorized subjects. Registration retry and case/whitespace duplicate classroom returned 409. |
| **B — Classroom distribution** | **PASS** | GUI created/published A1 History without student/assignment selection. Both approved A1 students discovered it. B1 and pending A1 were excluded and denied entry. After actual teacher approval during the active window, the pending student discovered it automatically and received only the shared remaining time. Approved students received identical published question IDs. |
| **C — Immediate results** | **PASS** | One correct, one incorrect, one unanswered, maximum 3: **1.00/3.00, 33.33%**. Full review/explanations appeared immediately. Later answer write returned 409. Duplicate entry/submission preserved one attempt/result. Refresh and sign-out/in retained the result. A supplementary all-unanswered submission produced **0.00/3.00**. |
| **D — Delayed results** | **PASS** | Submission navigated to waiting page. Result/history omitted grades, correct answers and explanations before release. The unchanged common deadline passed naturally; the ordinary finalizer released the result and the browser updated automatically. |
| **E — Reopened assessment** | **PASS** | Reopened the completed delayed assessment through the real dialog. Eligible A1 students received the copy; classroom/subject/release mode/content were preserved. Independent attempt/result and practice credit marker; previous grades and memberships unchanged. The copy finalized naturally. |
| Teacher immediate report | **PASS** | Report changed to one participant without reload while the assessment was still open. |
| Deadline concurrency/idempotency | **PASS** | Two simultaneous submissions started 3 milliseconds after the actual deadline; both returned 200, ordinary finalization closed the session, and the database held one result per attempt. Earlier immediate result compared identical after closure. |
| Account isolation | **PASS** | Same browser signed out from A1 and into B1. A1 history disappeared, B1 had its own classroom/subject data, and A1 result access returned 404. Another authenticated teacher was denied result access and classroom assessment creation. |
| Firefox released review | **PASS** | Native Firefox loaded the real released result and authoritative score. This was a result-view check, not all scenarios repeated in Firefox. |

Main run: **14 passed invariants** with actual network statuses and no page exceptions: [browser results](verification/classroom-results/browser-results.json), [scenario responses](verification/classroom-results/scenario-responses.json). Supplementary [deadline evidence](verification/classroom-results/deadline-results.json), [follow-up checks](verification/classroom-results/followup-results.json), [account/API comparison](verification/classroom-results/cache-check.json), [final API replay](verification/classroom-results/final-api-results.json).

Development assessment IDs:

- Immediate: `30eee87b-3e9d-4bb2-8bd1-57b15f9df044`.
- Delayed: `a26d7705-b374-486c-85af-96b9335651a5`.
- Delayed practice repeat: `256c7daa-2f89-45a2-a64f-180e5b0447c0`.
- Immediate practice repeat/deadline check: `98d7e1d6-40d2-473f-b0f9-7a6540510595`.

All four are naturally closed, have independent results and have **zero generation jobs**. Development records were retained, not deleted/reset. The initially pending student was intentionally approved during scenario B; that approval changed status without creating another membership.

Screenshots: [canonical classroom/multiple subjects](verification/classroom-results/one-classroom-multiple-subjects.png), [original affected account after repair](verification/classroom-results/canonical-classroom-after.png), [immediate review](verification/classroom-results/immediate-complete-review.png), [mobile review](verification/classroom-results/mobile-complete-review.png), [protected waiting state](verification/classroom-results/delayed-protected-waiting.png), [complete history](verification/classroom-results/complete-academic-history.png), [live teacher report](verification/classroom-results/teacher-immediate-live-report.png), [reopened report](verification/classroom-results/teacher-reopened-report.png), [Firefox review](verification/classroom-results/firefox-released-review.png).

The deadline evidence predates the final mode-specific submission-message wording correction. The [final API replay](verification/classroom-results/final-api-results.json) verifies idempotent confirmations correctly report availability for both immediate and already-closed results, with grades unchanged.

## Preservation and regression results

[Read-only final preservation/integrity check](verification/classroom-results/preservation-and-integrity.json):

- **15 previously released results unchanged**: same result ID, points, accuracy, release timestamp and attempt associations.
- **17 preexisting assessment schedules and academic associations unchanged**; historical release mode remains delayed. A previously scheduled assessment could close normally through its independently running worker; its lifecycle was not artificially frozen.
- **10 preexisting enrollment records unchanged**, including statuses/timestamps/year relationships. Four new fictional registrations account for all four new enrollments.
- **0 duplicate current memberships, 0 duplicate attempts, 0 duplicate results**.
- No AI generation jobs for the four new assessments.

| Check | Actual final result |
|---|---|
| Backend `pytest tests/unit -q` | **228 passed**, 0 failures/skips; existing Starlette/httpx deprecation warning |
| Frontend `npm test` | **84 passed across 21 files**, 0 failures/skips |
| Backend Ruff on affected/new code and verification programs | Passed |
| Frontend lint | Passed |
| TypeScript | Passed |
| Production frontend build | Passed; non-fatal Vite initial-chunk warning, approximately **515 kB** versus 500 kB heuristic |
| `git diff --check` | Passed |
| Actual A–E application verification | **PASS**, as individually qualified above |

New targeted regression coverage includes year-scoped database uniqueness/FK, current-class read semantics, assignment derivation/authorization without enrollment writes, default release policy and rejection of student targeting, Decimal 8/10 scoring, correct/incorrect/unanswered counts, immediate/delayed release, idempotent scoring, immutable submission ordering, complete review, response validation, waiting history/navigation, multiple-subject classroom rendering, account keys and transaction commit ordering. Existing worker retry, result privacy, eligibility, auth/cache, reopening and scoring tests remain enabled; no tests were removed or weakened. Existing test fixtures gained the newly required year/deadline metadata, and the premature-disclosure assertion now permits only the added non-sensitive timezone field.

Initial live checks caught the genuine commit-order defect and selector accessible-name issues, both corrected. Subsequent harness corrections handled multiple legitimate practice rows and avoided confusing the shared test-run suffix in a student's name with an assessment title. One read-only cache check overlapped an agent API restart and was rerun against the stable final server. These failed attempts were not counted as acceptance passes; final successful evidence is linked above. Browser transport failures now redact cookie/form-value diagnostics.

## Files changed for this task

Backend:

- New `backend/alembic/versions/9d34ac7102be_classroom_release_policy.py`.
- `backend/app/modules/academics/{models,router,service,student_enrollment}.py`.
- `backend/app/modules/auth/{router,dependencies,service}.py` — transaction scope and registration year; no JWT/CSRF/role policy change.
- `backend/app/modules/quizzes/{models,schemas,router,service,eligibility}.py`.
- `backend/app/modules/attempts/{router,service,workspace,workspace_schemas}.py`.
- New `backend/app/modules/results/{policy,scoring}.py`; updated `results/{router,service}.py`.
- `backend/app/workers/finalization.py` — shared scorer, same lifecycle/locking/retry behavior.
- New `backend/tests/unit/test_classroom_results.py`; fixture/contract updates in `test_student_workspace.py` and `test_result_privacy.py`.

Frontend:

- New `frontend/src/features/results/{AssessmentResultPage.tsx,AssessmentResultPage.test.tsx,StudentHistory.tsx,contracts.ts}`.
- `frontend/src/features/results/ResultsPage.tsx`, `frontend/src/App.tsx`.
- `frontend/src/features/attempts/AttemptPage.tsx`.
- `frontend/src/features/dashboard/{StudentDashboard.tsx,StudentDashboard.test.tsx,student.ts}`.
- `frontend/src/features/quizzes/{CreateQuizPage.tsx,ReviewQuizPage.tsx,ReopenAssessment.tsx,types.ts}`.
- `frontend/src/features/academics/types.ts`, scoped answer-review rules in `frontend/src/index.css`.
- New saved programs `frontend/tests/browser/classroom_results_{acceptance,followup,cache_check,final_api,preservation}.py` and `prepare_classroom_questions.py`.

Documentation: `docs/api.md`, regenerated `docs/openapi.json`, this report and `docs/verification/classroom-results/`. No files deleted. No package dependency, Docker, model, paid service or new infrastructure was introduced. Private test state is ignored and mode 0600; credentials are absent from the saved report/evidence.

## Remaining limits and startup

- Full A–E workflows were verified in Chromium, mobile layout in a 390-pixel browser viewport, and released review in native Firefox. Physical devices, screen-reader execution, all scenarios in Firefox, large-class/load testing and academic-year promotion through a real school's records were **NOT VERIFIED**.
- Teacher-owned academic-year identities remain distinct. Similarly named years/classes belonging to different academic contexts were not globally merged.
- Per-question shares are rounded for display as explained above; official school grades remain unsupported without an approved grading scale.
- The independently managed generation/finalization workers were not restarted or stopped. Live deadline checks used the normal already-running worker; current worker source shares the scorer also exercised by immediate submissions and the worker regression suite. No forced finalization or clock manipulation was used.
- Saved live acceptance creates labelled development fixtures and expects an initially pending test student; repeat a full fresh scenario with fresh private run state rather than re-approving a completed run's student. Read-only/idempotent verification programs can be rerun against existing completed fixtures while servers are running.

Use the existing foreground startup commands. The temporary unreachable-Ollama setting belongs only to the verification API process and does not change application `.env` configuration. Verification API/Vite are stopped before handoff, with both ports checked free and original workers checked alive: [teardown evidence](verification/classroom-results/server-teardown.json).
