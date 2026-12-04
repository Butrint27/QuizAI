# QuizAI product audit

**Date:** 4 December 2026, America/New_York. **Status: implementation suspended; application completion is not approved.**

This is an audit of the existing working tree, not a redesign or a new implementation phase. The only intended repository change in this audit is this report. No feature, component, endpoint, schema, academic record, enrollment, credential, configuration or model was changed. No server or worker was started, stopped or restarted. Existing processes may continue their own normal work independently of the audit.

## 1. Executive finding

The reported three-way inconsistency is explained by **different class identities with the same name, combined with an incomplete enrollment recovery journey**. The student has a pending enrollment in an older development class named **A1**. The latest non-development assessment belongs to another **A1**, created by another teacher in academic year **2026-2027**. That assessment's class has **zero enrollments of any status** in the inspected relationships. The current teacher therefore correctly sees no requests in their authorized classes, while the student correctly sees their older enrollment as pending.

The backend has not lost the request. The request is visible to the teacher assigned to the older class. Authorization by class ID is working as implemented. The product fails to explain the different contexts and supplies no normal student journey for correcting an existing pending enrollment or joining the intended new class.

The project's core assessment mechanisms are reusable: teacher-scoped APIs, curriculum snapshots, reviewed questions, common deadlines, persisted answers, finalization and delayed results. Passing those controlled workflows does not establish that ordinary users can establish the correct teacher–class–student relationship. Further implementation should wait for an approved ownership, enrollment and user-experience specification.

## 2. Evidence, method and limits

Evidence labels used below:

- **DB:** current persisted relationships read from the existing PostgreSQL database.
- **Handler:** current application read functions executed against that database inside a PostgreSQL-enforced read-only transaction.
- **Source:** a behavior or limitation directly established in the current implementation; a corresponding browser failure was not necessarily induced during this audit.
- **Tests:** existing isolated regression suites rerun during this audit.
- **Historical:** earlier stored browser evidence, not a new acceptance run.
- **Proposal / risk:** an option for the revised specification, or an unexercised boundary; not an implemented feature or a claim of a reproduced failure.

Database inspection used `SET TRANSACTION READ ONLY`; `SHOW transaction_read_only` returned `on`. Queries were bounded and selected relevant IDs, class/year metadata, counts and relationships. Student names, emails, password hashes, session tokens and private connection configuration are excluded from this report. There was no full-record database snapshot. Existing read handlers were called without an HTTP login to avoid creating sessions or audit records. These calls establish query results, **not a fresh browser-session or HTTP authentication test**.

The decisive handler observation was recorded at **2026-12-04 10:05 UTC / 05:05 America/New_York**. The database then contained 3 teachers, 4 students, 3 classes, 3 teaching assignments and 4 enrollments: 3 approved and 1 pending. All three classes were named A1. Public registration labels currently distinguish their grade/year; there were **no identical complete name+grade+year labels** in this snapshot.

No new registration, approval, transfer, publication, generation, attempt, finalization or browser acceptance scenario was created for this audit. Earlier evidence in [critical-functional-audit.md](critical-functional-audit.md) and [scheduling.md](scheduling.md) remains historical and limited to the scenarios those reports actually tested. Production build and full schema-drift checks were not rerun here. This audit does not certify every endpoint, security boundary, browser or deployment configuration.

## 3. Exact root cause of the enrollment incident

### 3.1 The actual records

IDs are included to make the distinction auditable; matching display names are not matching database identities.

| Entity | Observed identity / relationship |
|---|---|
| Latest non-development published assessment | Quiz `f9e5d8cb-d1fb-4305-becc-61aacde66bcf` |
| Its teacher | Teacher **T-current**, ID prefix `4a72c0d3` |
| Its class | **C-current**, ID `1e738601-bdd4-4b03-88b3-790b7d78ab23`; name A1; grade 10; year **2026-2027** |
| Its active assignment | Belongs to T-current and C-current; active at inspection |
| Pending enrollment | `60990dd7-7884-4f15-be2b-bd75314deb97`; student **S-pending**, ID prefix `ee6dc02e`; status `pending` |
| Class in that pending enrollment | **C-older**, ID `588b113f-583d-4acd-b255-6b0b9a88a348`; name A1; grade 10; year **QuizAI Development 4983af69** |
| Teacher assigned to C-older | **T-older**, ID prefix `4085a79b`; one active teaching association |
| C-current enrollment counts | Approved **0**; pending **0** |
| T-current unfiltered student-directory result | `items: []`, `has_more: false` |
| T-older unfiltered student-directory result | **3** enrollment rows, including **1 pending** |
| S-pending academic-context result | One enrollment: C-older, `pending` |
| Orphaned pending requests with no active/account-active teacher association | **0** in the inspected data |

A third development A1 exists in another year, grade 11. Its separately approved fictional student participated in the earlier successful acceptance workflows. That is not evidence that S-pending belongs to C-current.

```mermaid
flowchart LR
  S[Student S-pending] -->|pending enrollment| CO[C-older: A1 / development year]
  TO[Teacher T-older] -->|active assignment| CO
  TC[Teacher T-current] -->|active assignment| CC[C-current: A1 / 2026-2027]
  TC --> Q[Published assessment]
  Q -->|class_id| CC
  CC --> Z[0 approved / 0 pending enrollments]
```

### 3.2 Timeline matters

| Event | Persisted UTC timestamp |
|---|---|
| C-older created | 3 December, 11:53:45 |
| Pending enrollment created in C-older | 3 December, 16:03:13 |
| C-current created | 4 December, 08:52:28 |
| Current assessment published | 4 December, 09:55:29 |
| Current assessment closing time | 4 December, 10:15:29 |

**C-current did not exist when this pending enrollment was created.** The evidence establishes an old enrollment being treated by the human workflow as if it belonged to a later class. It does not establish that the student deliberately or accidentally selected the wrong currently available dropdown option. The intended class at original registration and the identity of the user's browser session were not captured; do not invent either.

### 3.3 Why each interface says what it says

| Interface | Actual implementation | Result for these records |
|---|---|---|
| Student dashboard | `GET /api/v1/academics/context` returns that student's enrollments; `DashboardPage` displays the generic pending notice if any is pending | S-pending's C-older enrollment is pending, so the notice is shown. It does not identify its class/year or responsible teacher. |
| Teacher student management | `GET /api/v1/academics/students`; membership query restricts class IDs to active teaching assignments of the current teacher | T-current's unfiltered query returns zero. C-older belongs to a different teaching association. Class/name filters are not required to produce the empty result. |
| Published assessment monitor | `GET /api/v1/quizzes/{id}/monitor`; eligible count is approved enrollments whose `class_id` equals the quiz's `class_id` | C-current has zero approved enrollments, hence zero eligible students. Pending enrollment elsewhere does not count. |
| Student assessment discovery | `GET /api/v1/student/quizzes` includes assessments for approved enrollment class IDs, plus the student's existing attempts | A pending membership in C-older does not grant access to C-current assessments. |
| Attempt creation | `begin_attempt` requires approved membership in the quiz's exact class, student role and an open shared time window | This student cannot begin the current assessment merely because both classes are named A1. |

The directory and context results above were verified by executing the existing handlers in a read-only session. Monitor eligibility was verified with its equivalent count query; the monitor itself calls `owned_quiz`, which takes a row lock even on reads and cannot be executed unchanged in a PostgreSQL read-only transaction. No HTTP 200 response or personal browser identity is fabricated from these handler checks.

Relevant sources: [academic context/directory](../backend/app/modules/academics/router.py), [assignment scope](../backend/app/modules/academics/repository.py), [monitor/report](../backend/app/modules/results/router.py), [student discovery](../backend/app/modules/attempts/router.py), [attempt eligibility](../backend/app/modules/attempts/service.py), [student notice](../frontend/src/features/dashboard/DashboardPage.tsx).

### 3.4 The missing recovery path

Registration creates an account and one pending membership. Afterwards:

1. There is no student-facing page or API to request another class, cancel/correct a pending request, or reapply after rejection.
2. Registering again is account creation, not enrollment correction; an existing email cannot simply become a second new user.
3. The transfer operation accepts **approved** enrollments only. It is not a pending-request correction mechanism.
4. Transfer also requires the acting teacher to have active assignments in both source and target classes. T-current cannot transfer or approve C-older's request; T-older does not gain access to T-current's private class simply because its name matches.
5. There is no application administrator role or administrative roster-resolution screen/API.
6. The database permits only one current `pending` or `approved` enrollment per student, across all classes/years. A new pending association cannot simply coexist with the old one.

This is a confirmed product dead end. A future approved resolution must establish the intended teacher/class and a controlled membership-correction policy. **No reassignment, approval, merge, transfer or data repair was performed.** Showing all teachers all requests, joining classes by name, or bypassing approval would weaken existing authorization and would not be a legitimate repair.

### 3.5 What this diagnosis does and does not establish

- Confirmed: the pending row exists, is attached to a different class, and is visible to its assigned teacher. The current class genuinely has no students. The current teacher has a valid active assignment.
- Confirmed: the complete teacher setup checklist reports every step `true` despite zero enrollments. Its counts are year 1, semester 1, class 1, subject 1, assignment 1, chapter 1, topics 10, quiz 1. Enrollment readiness is absent from the checklist and publish prerequisites.
- Not supported as the cause: lost registration data, a missing request row, an orphaned pending request, a same-class request rejected by the list query, or a class-name join malfunction.
- Not established: who clicked what at original registration, a current personal-session cache trace, or a current authenticated network response. A stale screen can be an additional issue, but changing cache behavior would not change the confirmed class-ID mismatch.
- Publishing to an empty class is allowed by current code. Whether it must be blocked, warned about, or permitted for future enrollment is a **product-policy decision**, not an invented existing requirement.

A repeatable, narrowly scoped read-only diagnostic is:

```sql
BEGIN TRANSACTION READ ONLY;
SELECT
  e.id AS enrollment_id, e.status AS enrollment_status,
  e.class_id AS enrolled_class_id, ec.name AS enrolled_class,
  ey.name AS enrolled_year,
  q.id AS quiz_id, q.teacher_id,
  q.class_id AS assessment_class_id, qc.name AS assessment_class,
  qy.name AS assessment_year,
  (SELECT count(*) FROM enrollments x
    WHERE x.class_id = q.class_id AND x.status = 'approved') AS eligible,
  (SELECT count(*) FROM enrollments x
    WHERE x.class_id = q.class_id AND x.status = 'pending') AS pending_in_quiz_class
FROM enrollments e
JOIN classes ec ON ec.id = e.class_id
JOIN academic_years ey ON ey.id = ec.academic_year_id
CROSS JOIN quizzes q
JOIN classes qc ON qc.id = q.class_id
JOIN academic_years qy ON qy.id = qc.academic_year_id
WHERE e.id = '60990dd7-7884-4f15-be2b-bd75314deb97'
  AND q.id = 'f9e5d8cb-d1fb-4305-becc-61aacde66bcf';
ROLLBACK;
```

## 4. Workflow audit

### 4.1 Teacher experience

| Stage | What exists / can be reused | Complexity, missing capability or contradiction |
|---|---|---|
| Account access | CLI teacher provisioning; login, revocable sessions, profile and password change | Ordinary setup depends on a locally provisioned account. No organizational onboarding or administrator workflow exists. |
| Academic setup | Year, semester, class, subject and assignment create/edit/archive forms with scoped services and validation | Five prerequisite resource types before curriculum; ownership rules are exposed indirectly through which dropdowns happen to be populated. New teachers create private versions of entities that users may think are school-wide. |
| Dashboard | Server-derived counts, quick actions and seven-step checklist; contextual statistics retry | Checklist can be entirely complete with no enrolled students. It mixes setup, curriculum and first-quiz existence with no audience readiness. Counts across pages have different ownership/active-assignment semantics. |
| Students | Scoped directory, search, class filter, approve/reject, approved-student transfer and result link | Buried under Academic management; class labels omit year/teacher context; pending requests in another workspace are invisible by design. No supported pending correction or receiving-teacher reconciliation. |
| Curriculum | Class/subject completion, reusable chapters/topics, backend scope validation | Manual display positions and detailed progress configuration are required. Assignment context is selected independently on curriculum and quiz creation pages. Shared legacy subjects imply shared editable curriculum, with no explicit co-teacher editing policy. |
| Draft creation | Completed-scope filtering, question count, difficulty, English setting, points | No class/audience review at creation; default first assignment may differ from the previous page's choice. Empty/loading/error states sometimes imply prerequisites are missing before the query has resolved. |
| AI generation/review | Durable jobs, saved batches, explicit retries, per-question editing/approval, scope snapshots | Long CPU inference and worker availability remain operational dependencies. Question editing and scheduling share one large page. Retry/progress exists, but no worker-health explanation establishes why a queue is idle. |
| Publish | Immediate server timing, future scheduling, duration validation, timezone/close summary, approval guard | Audience/class/roster is not part of the scheduling summary. Zero approved students does not trigger audience-specific guidance. The product has no approved rule for empty audiences or later approvals. |
| Monitor/report | Participation counts, attempts and delayed rankings | Live count uses current approved memberships; final report uses historical memberships plus participants. Those are intentionally different queries but are not explained to users. The review page does not continuously refetch published quiz status. |
| Results/export | Ownership-scoped released results, filters, student drill-down, Decimal points, CSV protections | Overview, live list, review/monitor and results require multiple context switches. Some summaries are actual loaded rows rather than a universal count. Detail report UI does not expose all API pagination. |

### 4.2 Student experience

| Stage | What works as implemented | Gap / contradiction |
|---|---|---|
| Registration | Active class/year/assignment discovery; student-only creation; one pending enrollment; grade/year label | Global public list includes development and other teachers' classes. No invitation or teacher binding is supplied. Gmail-only restriction does not verify identity. Class choice is tied to initial account creation. |
| Waiting for approval | Correct persisted pending state | Generic message does not say which class/year or who must approve. No request detail, request history, correction, cancellation, reapplication or class-joining workflow. |
| Assessment discovery | Approved-class assessments plus historical attempts; pending students excluded | Student cannot infer why a particular teacher's quiz is missing. The dashboard combines available and previous assessments. The Start button is not disabled by future opening time. |
| Assessment attempt | Ownership, enrollment at entry, common deadline, server-synchronized timer, persisted answers, optimistic revisions and confirmation | Disconnected/save-conflict paths have less direct component coverage. The consequences of withdrawal/transfer during an existing attempt are not specified to users. |
| Submission / expiry | Answers lock; score hidden until common close and successful finalization | Finalization-worker failure can leave students waiting; no product-level support/recovery policy is presented. This is an operational dependency, not permission to release scores early. |
| Academic history | Private released results, points/accuracy/chart, result pagination | Does not supply membership management or explain which teacher/class a pending request concerns. |

## 5. Confirmed findings versus risks and proposals

### 5.1 Confirmed findings

“Source-confirmed” means the exact current branch/predicate exists, not that a new user-facing failure was induced during this audit. Severity is a planning aid for the next specification, not authorization to implement it.

| ID / priority | Finding | Evidence and practical effect |
|---|---|---|
| F01 — P0 product blocker | Current student/assessment membership mismatch | **DB + Handler.** Different class IDs and teacher associations reproduce the incident. Authorization correctly rejects cross-class visibility; the human workflow cannot reach the intended audience. |
| F02 — P0 product blocker | No pending-enrollment correction/join/reapply journey | **Source.** Registration-only creation, approved-only transfer, teacher scoping, and no relevant student endpoint. The affected student cannot solve the mismatch using the existing application. |
| F03 — P1 | Pending state lacks actionable identity | **Source + DB.** Student banner says only “awaiting teacher approval”; it omits the actual old class/year and responsible association. Teacher directory and class filters often show only A1. |
| F04 — P1 | Setup completion is not classroom readiness | **Handler.** All seven steps are true with zero enrollments. Enrollment is not a checklist condition or scheduling-summary item. The readiness policy itself still needs approval. |
| F05 — P1 | Approval freshness is not coordinated | **Source.** StudentsPage has no polling; approval invalidates only `students`. Student `context` has no interval while assessment discovery polls every 15 seconds. An already-open student screen can retain a pending banner after the quiz list changes. Focus/refetch can recover it; this is not the incident's primary persisted cause. |
| F06 — P1 | Future assessment exposes an enabled Start action | **Source.** Dashboard disables only on start mutation, closed or cancelled status, not `opens_at`. Backend correctly rejects early entry. UI can offer an action it knows the server will refuse. No early-entry bypass is alleged. |
| F07 — P1 | Published assessment status can stay stale on review page | **Source.** Quiz detail refetches periodically only while generating. Monitor polls, but does not update the quiz-detail status; final report query is enabled by detail status `closed`. A page can keep the old state until a refetch/navigation/focus event. |
| F08 — P1 | “Scheduled” versus actually open is not a coherent displayed lifecycle | **Source.** Publish sets `scheduled`; source inspection found no normal transition assigning `active`. Actual entry is time-based and works, while several screens display raw status. Immediate/open assessments can still read “scheduled”. |
| F09 — P2 capacity defect | Some lists silently expose only the first 100 quizzes | **Source.** Teacher list API has offset, but dashboard/My quizzes/live UI do not page it. Live UI filters that first general page locally, so an older live assessment can be absent. Student dashboard also has a 100-item discovery limit without paging; results history has separate pagination and should not be confused with that limit. Not triggered by this small dataset. |
| F10 — P2 | Error and empty states remain conflated in some pages | **Source.** QuizList and Results can render an error plus “no ... match”; CreateQuiz/Curriculum can show no-assignment guidance while context is still loading. Dashboard/Academic management have better separation and are reusable examples. |
| F11 — P2 | Server field validation is reduced to a generic form error | **Source.** Global validation response replaces messages with “Invalid value”; client discards non-string `detail`. Sensitive-input redaction is good, but ordinary validatable fields do not get specific server feedback. Local schedule validation improves only that form. |

### 5.2 Architectural limits and unverified boundary risks

These require explicit decisions or additional approved verification; do not report them as reproduced data corruption or authorization breaches.

| Item | Established design fact | Boundary / decision needed |
|---|---|---|
| Private classroom model versus shared school model | Teacher-owned years/classes/subjects coexist with legacy shared associations; no school/organization entity or admin role | Decide whether A1 is one school-wide class or an independent teacher classroom. Current private resources cannot simply be adopted by another teacher. Removing scope checks is not an answer. |
| One current enrollment per student | The actual PostgreSQL partial unique index enforces one row with status pending/approved per student | If the revised product expects a student to join multiple independent teacher classrooms, that requirement conflicts with the current model. If classes are canonical school cohorts, it may be appropriate. No schema change is approved here. |
| Cross-teacher transfer | Requires approved enrollment plus source and destination assignments owned by the same acting teacher | Moving between privately owned teachers' classes is not a supported receiving/sending workflow. Resolve responsibility/consent before deciding API or schema changes. |
| Inactive accounts and eligibility counts | Monitor counts approved enrollment rows, while authentication rejects inactive accounts | Could overstate eligible students after an account is disabled. No inactive-user counterexample was reproduced in this audit. |
| Deactivated approvers | Registration checks active class/year/assignment, not teacher account activity | Could accept a request without a currently usable approver. Current pending request has an active association to an active teacher; it is not orphaned. |
| Roster timing | Late approved membership can enter before the common close; monitor is current roster, final report uses historical approvals/ended times plus attempts | Decide whether audience is fixed at publication, opening, or dynamic. Preserve shared closing time whichever policy is selected. Current final-report query already preserves historical participants. |
| Semester scope | Curriculum progress is keyed by class/subject/chapter/topic, not assignment/semester | Decide whether selecting a new semester should preserve or reset completion. The current selector suggests a context distinction that the progress model does not encode. |
| Shared legacy curriculum | Subject-authorized teachers can edit its chapters/topics; progress is class-specific | Decide co-teacher editing responsibilities. Published question/scope snapshots remain separately protected. No unauthorized edit was attempted. |
| Runtime readiness | Health/readiness principally checks database; AI diagnostics checks Ollama/model availability; two separate workers are required | Queue processing, inference performance and timely release are not established by a green database endpoint. No worker heartbeat/backlog UX exists. |
| Read-route locking / contracts | `owned_quiz` takes `FOR UPDATE`, including detail/jobs/monitor/report callers; many response shapes are hand-built dicts | Separate read/write locking and explicit response contracts may be future maintenance improvements; no performance regression or response mismatch was induced here. |
| Operational/development data coexistence | Two development classes and their approved test students coexist with the current classroom; all eligible classes are public registration options | Explain how fictional records are identified and kept out of ordinary user choices without a reset. No record cleanup, hiding implementation or new Environment feature was introduced. |

## 6. What should be simplified — proposals only

These are principles/options for the revised specification, **not new requirements assumed or implemented by this audit**.

1. **Make class identity and membership understandable first.** A student should be able to identify the actual classroom and responsible teacher, see request status, and follow an approved correction path. Choose whether entry uses invitations, class codes, a controlled catalog or another mechanism; do not add all of them by default.
2. **Decide the shared/private ownership model before changing screens.** A school-wide A1 and a teacher's personal classroom are different products. The current model mixes those expectations. Define who creates canonical periods/classes and who may approve, transfer, reject or correct membership.
3. **Reduce initial teacher choices.** The teacher-facing task is to prepare a class and assessment, not navigate five resource editors. Consider defaults or grouped setup after required policy is approved. Existing validators and services can remain underneath a simpler journey.
4. **Carry context between tasks.** Preserve and display the chosen year/class/subject as the user moves between curriculum, roster and quiz creation. Distinguish class names with enough approved context; do not rely on opaque IDs or always selecting the first assignment.
5. **Give publication an audience review.** Show the selected classroom, approved/pending counts and any audience condition. Decide whether an empty class is a warning or a block, especially for future scheduling. This must not automatically approve students.
6. **Use one clear assessment lifecycle.** Organize teacher actions around prepare, review, schedule/open, close and results. Decide which current dashboard/list/detail/report destinations remain useful rather than adding more navigation or repeating the same action everywhere.
7. **Keep technical administration separate from teaching tasks.** Display-position integers, worker terminology, raw enum names and low-level recovery details need not dominate ordinary flows. Operational failures still need honest, actionable explanations.
8. **Keep the student journey short.** Identify membership and next available assessment; explain waiting, scheduled, open, submitted and released states. The server must remain authoritative for entry, answer writes and result release.
9. **Retain native scheduling and fair timing mechanisms unless the approved UX changes them.** The recent schedule controls solve a narrow input problem; they do not solve audience identity. Avoid another visual rewrite as a substitute for domain decisions.
10. **Design failures and recovery alongside happy paths.** Wrong/old classroom, rejected request, absent worker, expired schedule, refresh and account switching must be ordinary acceptance cases, not afterthoughts.

## 7. Database and domain relationship audit

There are **20 mapped application tables**. Read-only metadata inspection found **21 public base tables including `alembic_version`**, with current revision `4b72c8d901ef`. No migration was run. Five existing guard triggers were present: `guard_quiz_publication`, `guard_questions`, `guard_options`, `guard_topics`, `guard_student_answers`. This is targeted metadata verification, not a full fresh schema-drift certification.

| Relationship area | Existing integrity / useful behavior | Limitation relevant to product design |
|---|---|---|
| Users / sessions / audit | Roles limited to teacher/student; revocable auth sessions; password hashes; event audit records | No admin/school membership role; audit events are not an end-user support workflow. |
| Years → semesters/classes | Date checks, grade constraints and matching-year composite keys | Years can be teacher-owned; equal class/year labels can still represent different entities across workspaces. |
| Teaching assignments | Ties teacher, class, subject, year and semester; quiz composite FK preserves that association | Active assignment is both teaching context and authority over membership. “I created a class” and “I can manage its roster” are not uniformly equivalent predicates. |
| Enrollments | References student/class and optional approver; approved state requires approver/time; one current membership partial unique index | No target teacher/request reason or correction workflow; pending transfer is unavailable. No enrollment uniqueness by display name is intended. |
| Curriculum | Subject chapters/topics; class-specific completion; positions and uniqueness constraints | No direct semester scope; manual ordering and subject-sharing policies affect UX. |
| Quizzes / scope / questions / options | Class/context identity, copied curriculum labels, four-option/one-correct publication validation, database publication guards | No explicit invited audience object; publish prerequisites focus on content/timing rather than usable membership. No normal edit route for draft title/settings after creation. |
| Attempts / answers | One attempt per student/quiz; composite FKs preserve quiz/class/enrollment and option/question relationships; optimistic revision and common deadline | Correctly prevents a same-name-class shortcut. Enrollment changes during an existing attempt need an explicit product policy. |
| Results | One result per attempt, Decimal points, count/score constraints and delayed release | “Earned extra points” is not an official grading system; reporting should keep that distinction. |
| Generation jobs | Durable requested configuration, bounded retries, lease recovery, batch checkpoints, inference outside long DB transactions | Local hardware and independent worker operation constrain latency; progress alone does not establish educational quality. |

All mapped foreign keys use restrictive deletion rather than destructive cascades. Retain historical relationships and published snapshots. A redesign need not discard this integrity layer. No orphaned-request claim or corrupted FK was established by the inspected incident.

## 8. API audit

Current-source OpenAPI registers **60 operations**: 58 under `/api/v1` and 2 health endpoints. This is a source route inventory, not a claim that all 60 were exercised live in this audit. The observed enrollment problem is a relationship/recovery failure, not evidence that `/academics/students` is missing.

| Domain | Existing contract and authority | Gaps / reuse implications |
|---|---|---|
| Authentication | Public class discovery, register/login; session-dependent identity/profile/password/logout; Origin/CSRF for writes | No student enrollment lifecycle separate from account creation; no email verification/recovery/admin onboarding API. Retain session and role checks. |
| Academic context/catalog | Authenticated role-dependent context/classes/subjects; teacher periods and management | Shapes/predicates differ between owner visibility, all historical association visibility and active teaching authority. Clients must not infer roster access from a class card alone. |
| Enrollment/directory | Teacher-scoped list/search, pending decision, approved-only transfer | No student request/cancel/change/reapply endpoints; no cross-teacher reconciliation. Legacy `/enrollments` and newer `/students` duplicate parts of list functionality. |
| Curriculum | Teacher-assignment authorization; chapters/topics create/edit; completion update | No dedicated UI for all existing edit capabilities, and progress does not use semester ID. Keep completed-scope checks. |
| Quiz lifecycle | Teacher-owned list/create/detail, question edit/delete/order, publish, cancel | No general draft settings/title edit endpoint. List paging exists in API but is not carried through all UI. No audience review/readiness response. |
| AI jobs | Teacher-owned durable generation/status/list/retry | Local model/worker dependence; API still admits `sq` language even though UI scope is English-only. That is contract/scope drift, not authorization to implement Albanian. |
| Student assessments | Authenticated discovery/attempt reads, student/enrollment guard on start, owned answers/submit | Discovery/time/action semantics should be made consistent; no membership-resolution endpoint. Preserve entry and shared-deadline enforcement. |
| Results/monitor | Teacher/student resource-scoped released results; teacher export/monitor/report | Current versus historical roster semantics need clear definitions. Some response models are implicit dictionaries rather than explicit validated DTOs. |
| Diagnostics | Health/database readiness; public service/model status | Readiness does not certify worker operation or teaching workflow. `system/status` retains a hardcoded `implemented_pending_acceptance_verification` string; it is not a measured product acceptance status. |

The dependency structure is a modular monolith and can be retained. Some shared DB/auth aliases and serialization helpers live in `academics/router.py` and are imported by other routers, creating avoidable module coupling. Frontend types and server dict fields are maintained separately. These are maintenance limitations to consider after product scope is settled, not reasons for a major refactor during this audit.

### Navigation and route structure

| Area | Current routes | Audit finding |
|---|---|---|
| Teacher overview | `/dashboard`, `/quizzes`, `/assessments/live` | Related lists overlap; preserve useful behaviors while deciding a simpler primary navigation. Live route is real, not a placeholder. |
| Academic setup | `/academics` and `/academics/{years,semesters,classes,subjects,assignments,students}` | Real CRUD tabs; Students is nested behind technical setup and depends on a management fetch before rendering. |
| Assessment preparation | `/curriculum`, `/quizzes/new`, `/quizzes/:id` | Route guards exist; context is local to each page instead of a carried classroom task. Review mixes generation, content editing, scheduling and monitoring. |
| Student | `/dashboard`, `/attempts/:id`, `/results` | Short sidebar; missing enrollment-detail/recovery destination. |
| Shared | `/login`, `/register`, `/profile` | Shared shell/profile; auth caches cleared on login/logout helps account isolation. |
| Unknown paths | Catch-all redirects to dashboard | A malformed link silently becomes a dashboard visit rather than explaining a missing destination. Academic unknown sections have their own explicit message. |

Teacher routes are guarded in the frontend and backend. The frontend guard is not the security boundary. Attempt/result ownership remains enforced on the server. No new authorization bypass was demonstrated.

## 9. Reusable frontend and backend assets

| Asset | What should be retained or adapted after approval |
|---|---|
| [Workspace](../frontend/src/components/shared/Workspace.tsx) and responsive styles | Role-aware navigation, scrollable sidebar, visible account controls and mobile menu. A simpler information architecture can use the existing shell. |
| [Feedback](../frontend/src/components/ui/Feedback.tsx) | `PageTitle`, `Loading`, `Empty`, `ErrorMessage`; make state distinctions consistent instead of introducing page-specific placeholders. |
| [ConfirmDialog](../frontend/src/components/ui/ConfirmDialog.tsx) | Existing focus/confirmation behavior for consequential actions. |
| [API client](../frontend/src/lib/client.ts) and [AuthProvider](../frontend/src/context/AuthContext.tsx) | Cookie credentials, CSRF headers, session expiry, cache clearing and no token in localStorage. Safe field-specific validation can be designed without removing these protections. |
| [Academic hooks](../frontend/src/features/academics/hooks.ts) / [management helpers](../frontend/src/features/academics/management.ts) | Shared reads, payload construction and invalidation. Query scopes/freshness should align with approved membership semantics. |
| [QuestionEditor](../frontend/src/features/quizzes/QuestionEditor.tsx) and payload helper | Scope-aware review, approval, ordering and structured options; preserve immutable-published behavior. |
| [ScheduleForm](../frontend/src/features/quizzes/ScheduleForm.tsx) / scheduling helpers | Native accessible inputs, explicit timezone, minute-only 24-hour selection, duration and summary validation. Add audience context only after its policy is approved. |
| [GenerationProgress](../frontend/src/features/quizzes/GenerationProgress.tsx) | Saved-batch progress, bounded-failure/resume explanation. Keep inference implementation details secondary to user tasks. |
| [Countdown hook](../frontend/src/hooks/useCountdown.ts) | Server-time basis plus monotonic elapsed time; late entrants retain the shared deadline. |
| Dates/results/chart/export | Existing timezone formatting, released-only queries, data table/filter/chart patterns and CSV defenses. Decide display timezone consistently rather than silently changing it across pages. |
| Academic services / permissions / DB constraints | Reuse scoped persistence, parent validation, archive guards, foreign keys and history protection. |
| Attempt/scoring/finalization/generation services | Retain authoritative timing, revision checks, Decimal scoring, idempotency, publication guards, durable jobs and transaction boundaries. |

Some tables/forms/filters are repeated page markup rather than shared primitives. That is not a mandate to generalize everything. Stabilize the approved journeys first, then extract repetition that actually helps them. No replacement component framework or dependency is justified by this audit.

## 10. Automated coverage and the verification gap

### Rerun during this audit

| Check | Actual result |
|---|---|
| Backend `pytest tests/unit -q -p no:cacheprovider` | **170 passed**, zero failures/skips, 5.44 seconds; one existing Starlette/httpx deprecation warning |
| Frontend `npm test` | **61 passed**, 17 files, zero failures/skips, 15.30 seconds |
| Frontend lint | PASS |
| TypeScript checking | PASS |
| New browser acceptance / model inference / production build | **Not run in this audit** |
| Existing opt-in read-only integration tests | Inspected, **not run**; gated by `QUIZAI_LIVE_CHECKS=1` |
| Database incident checks | Actual enforced read-only relationship queries and selected existing handlers; no data setup |

These are behavior-test counts, **not a line/branch-coverage percentage**. No tests were weakened, changed or added during this audit. Logs were kept under `/tmp/quizai-product-*.log`; decisive relationships and results are reproduced in this report so conclusions do not depend on temporary files.

### What is covered and what is not

| Area | Existing useful coverage | Important missing acceptance case |
|---|---|---|
| Auth | Password hashing, JWT/signature/expiry, session/CSRF, role restrictions, registration input and invalid class | Successful existing-user enrollment change is absent because no workflow exists; no dedicated AuthPage/AuthProvider component test establishes the full membership journey. |
| Academic management | Owned create/edit validation, parent/year checks, legacy boundaries, archive guards, scoped student search; form/dropdown tests | Student enrolled in one A1 while a different teacher publishes to another A1; visibility/recovery across both accounts. |
| Routes/navigation | App route cases and Workspace tests | Many App route tests mock page components; they establish destination selection, not a connected business journey. |
| Dashboard | Failed statistics, retry and primary action count | Enrollment banner freshness after another account approves; class identity and recovery for an older request. |
| Student management | Mocked approve/refresh and API scope query | Pending request outside current teacher's assignments and a clear, permitted recovery path; current tests correctly enforce isolation but do not address user intent. |
| Curriculum/create | Completed scope, dependent choices, positions, creation payload and reset behavior | Carrying the same selected classroom from curriculum to quiz creation, and co-teacher/semester policies. |
| Scheduling | Input validation, server timing, future/legacy contract, approval, rollover; historical Firefox/Chromium timed scenarios | Audience readiness and relation to enrolled students; current scheduling tests intentionally begin with the matching fictional enrollment. |
| Attempts/results | Scoring/rounding, deadline/write locks, submit idempotency, result privacy, finalizer behavior, countdown and CSV protection | No dedicated AttemptPage/ResultsPage component test file; historical browser scenarios cover happy paths but not every disconnect, transfer, rejected request or worker outage. |
| Lists/reporting | Source scoping, privacy and some filtered links | No dedicated QuizListPage component test and no >100-quiz/live-filter acceptance; no proof all pagination paths remain discoverable. |
| Runtime/DB | Registry, composite keys, transaction safety, initialization, diagnostics, workers/leases/batch isolation | Unit mocks are not a migration or live authorization matrix. Read-only integration tests do not create conflicting real class memberships. |

Earlier live acceptance deliberately selected the newly created teacher's exact class/year when registering its fictional student. The scheduling tests reused that already matching approved fictional student. Both are valid narrow evidence, but neither tests an existing pending student from another class. The current failure is therefore compatible with all suites passing.

### Acceptance cases required after an approved specification

Before another broad readiness claim, the revised product should define and then verify:

- Student registration/join targets the intended teacher/class and displays that identity throughout approval and assessment discovery.
- Existing pending student requests the correct newer classroom; old/new teacher scopes remain protected.
- Rejection, withdrawal, reapplication and transfer each have an intentional supported outcome.
- Equal class names across years/teachers remain unambiguous without relying on invisible IDs.
- Approval in one session updates the student view predictably without contradictory cached notices.
- Empty-audience publication follows the approved warning/block policy.
- Future/open/closed actions match authoritative time and recover from deadline/finalization changes.
- Existing attempts, results and historical enrollment remain intact after approved membership changes.
- Multi-teacher and multi-class behavior follows the chosen domain model rather than accidental private clones.
- Boundary cases include over 100 records, worker outages, save conflicts, refresh and browser back/forward.

This is a proposed future acceptance set, not tests secretly implemented or cases claimed passed now.

## 11. Decisions required from the revised product specification

The next phase needs answers to these product questions before implementation, not another collection of cosmetic corrections:

1. Is a class a shared school cohort or a teacher-owned classroom? Can a student belong to more than one concurrently?
2. Who creates academic periods/classes and who owns approval, rejection, correction, transfers and archival? Is an administrator role actually required?
3. How does a student identify/join the intended classroom, including after account creation and after a pending/rejected/old enrollment?
4. Is assessment audience fixed at publication/opening, or can approved students join until the common close? What happens with zero approved students?
5. What should each role see while waiting, missing membership, outside the time window, transferred, rejected or awaiting finalization?
6. Which setup details should be explicit versus defaulted/grouped, and which teacher destinations are essential?
7. What scope do curriculum and completion have across teachers, semesters and years?
8. How will existing/development/legacy records be reconciled while preserving history and authorization? Any data repair needs its own approved scope.
9. What operational support is expected for local inference, worker outages, account recovery and educational question quality?

No particular answer or redesigned screen is assumed here. Preserve the current system while these decisions are approved. **The application is not declared complete.**

## Appendix: complete current-source operation inventory

This inventory was generated from the current FastAPI application's OpenAPI after importing the existing routers. “Registered” does not mean newly live-tested. It is included to distinguish existing reusable endpoints from missing product journeys.

| Method | Current source path | Handler operation |
|---|---|---|
| GET | `/health` | Health |
| GET | `/health/ready` | Ready |
| GET | `/api/v1/ai/status` | Ai Status |
| GET | `/api/v1/system/status` | Service Status |
| GET | `/api/v1/auth/classes` | Registration Classes |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/login` | Login |
| GET | `/api/v1/auth/me` | Me |
| PATCH | `/api/v1/auth/me` | Edit Profile |
| POST | `/api/v1/auth/logout` | Logout |
| POST | `/api/v1/auth/change-password` | Change Password |
| GET | `/api/v1/academics/context` | Context |
| GET | `/api/v1/academics/classes` | Classes |
| POST | `/api/v1/academics/classes` | Create Classes |
| GET | `/api/v1/academics/subjects` | Subjects |
| POST | `/api/v1/academics/subjects` | Create Subjects |
| GET | `/api/v1/academics/periods` | Periods |
| GET | `/api/v1/academics/enrollments` | Enrollments |
| POST | `/api/v1/academics/enrollments/{enrollment_id}/decision` | Decision |
| POST | `/api/v1/academics/enrollments/{enrollment_id}/transfer` | Transfer |
| GET | `/api/v1/academics/management` | Academic Management |
| POST | `/api/v1/academics/years` | Create Years |
| PUT | `/api/v1/academics/years/{resource_id}` | Edit Years |
| POST | `/api/v1/academics/semesters` | Create Semesters |
| PUT | `/api/v1/academics/semesters/{resource_id}` | Edit Semesters |
| PUT | `/api/v1/academics/classes/{resource_id}` | Edit Classes |
| PUT | `/api/v1/academics/subjects/{resource_id}` | Edit Subjects |
| POST | `/api/v1/academics/assignments` | Create Assignments |
| PUT | `/api/v1/academics/assignments/{resource_id}` | Edit Assignments |
| POST | `/api/v1/academics/{kind}/{resource_id}/archive` | Archive Academic Resource |
| GET | `/api/v1/academics/students` | Student Directory |
| GET | `/api/v1/curriculum` | List Curriculum |
| POST | `/api/v1/curriculum/chapters` | Add Chapter |
| PUT | `/api/v1/curriculum/chapters/{chapter_id}` | Edit Chapter |
| POST | `/api/v1/curriculum/chapters/{chapter_id}/topics` | Add Topic |
| PUT | `/api/v1/curriculum/topics/{topic_id}` | Edit Topic |
| PUT | `/api/v1/curriculum/progress` | Set Progress |
| GET | `/api/v1/quizzes` | List Quizzes |
| POST | `/api/v1/quizzes` | Create |
| GET | `/api/v1/quizzes/{quiz_id}` | Detail |
| PUT | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | Edit Question |
| DELETE | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | Remove Question |
| PUT | `/api/v1/quizzes/{quiz_id}/order` | Reorder |
| POST | `/api/v1/quizzes/{quiz_id}/publish` | Schedule |
| POST | `/api/v1/quizzes/{quiz_id}/cancel` | Cancel |
| POST | `/api/v1/ai/quizzes/{quiz_id}/jobs` | Generate |
| GET | `/api/v1/ai/quizzes/{quiz_id}/jobs` | Quiz Jobs |
| GET | `/api/v1/ai/jobs/{job_id}` | Job Status |
| POST | `/api/v1/ai/jobs/{job_id}/retry` | Retry |
| GET | `/api/v1/student/quizzes` | Discover |
| POST | `/api/v1/quizzes/{quiz_id}/attempts` | Start |
| GET | `/api/v1/attempts/{attempt_id}` | Attempt Detail |
| PUT | `/api/v1/attempts/{attempt_id}/answers/{question_id}` | Answer |
| POST | `/api/v1/attempts/{attempt_id}/submit` | Submit Attempt |
| GET | `/api/v1/attempts/{attempt_id}/result` | Attempt Result |
| GET | `/api/v1/results` | List Results |
| GET | `/api/v1/results/export` | Export |
| GET | `/api/v1/results/summary` | Summary |
| GET | `/api/v1/quizzes/{quiz_id}/monitor` | Monitor |
| GET | `/api/v1/quizzes/{quiz_id}/report` | Assessment Report |
