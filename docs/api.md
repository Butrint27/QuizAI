# API contracts

The authoritative request schemas and field constraints are in [openapi.json](openapi.json), generated from the implemented FastAPI application. Interactive documentation is available at /docs and /redoc.

Authentication uses HttpOnly JWT cookies. Writes require Origin: http://localhost:5173 (or another explicitly configured CORS origin); authenticated writes also require X-CSRF-Token from the readable quizai_csrf cookie. No bearer token is stored in localStorage. Student and teacher dependencies re-check account and session state per request.

Expected statuses: 401 missing/expired session, 403 role/origin/CSRF rejection, 404 inaccessible resource, 409 stale revision/state/integrity conflict, 422 invalid form/schedule/scope, 429 local auth throttling, 503 database unavailable. Errors exclude submitted password values and driver details.

| Method | Path | Operation |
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
| GET | `/api/v1/academics/subjects` | Subjects |
| GET | `/api/v1/academics/periods` | Periods |
| GET | `/api/v1/academics/enrollments` | Enrollments |
| POST | `/api/v1/academics/enrollments/{enrollment_id}/decision` | Decision |
| POST | `/api/v1/academics/enrollments/{enrollment_id}/transfer` | Transfer |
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

## Important contracts

- /health is liveness only; /health/ready checks database identity, query, revision and physical schema and returns 503 when unavailable. AI status remains separate. Public responses do not disclose credentials, revision identifiers or raw diagnostics. The CLI gives detailed safe pass/fail checks.
- Registration accepts first_name, last_name, Gmail email, password, password_confirmation and an actual class_id. It always creates a student with pending enrollment; teacher role fields are forbidden. /auth/classes lists available classes without exposing students.
- Academic context and curriculum are scoped to current teaching assignments; students see their own enrollment context and approved-class subjects. Initial periods/classes/subjects/assignments are established through the controlled local import, not public privilege assignment. Enrollment decisions and transfers require teacher access to the relevant classes.
- Quiz creation accepts a teaching assignment, completed chapter/topic scope, title, difficulty, language, question_count and Decimal-compatible max_points. Generation creates a durable job; the worker must be running. Questions remain unapproved until reviewed.
- Student attempt start is idempotent and eligible only in the published opening/closing window. Existing attempts are resumed without adding time. GET attempts includes questions/options and saved choices/revisions, never explanations or correctness. Answer PUT requires selected_option_id (nullable) and expected_revision (zero for first save). Stale writes return 409.
- Submission locks answers; a response contains state and release time without score. Direct result calls return locked/pending with no score until common close and successful finalization. All result lists, summaries, assessment reports and CSV exports enforce the same release boundary and resource ownership.
- Result filters support quiz_id, class_id, subject_id, academic_year_id, semester_id, student_id and timezone-aware after/before. Sort options: highest, lowest, name, date, points. Lists support bounded offset/limit; CSV requires teacher access and at most 10,000 filtered rows. Academic report rankings use equal score ties without speed bonuses.
- Assessment monitor reports participation only. Reports remain locked during an active assessment. Absence is counted separately and does not create a zero result.

No API exposes configuration passwords, JWT signing keys or password hashes. No endpoint changes official school grades.

## Runtime and recovery additions

POST /api/v1/ai/jobs/{job_id}/retry resumes a failed unchanged draft from validated saved batches. Teacher job status includes completed_questions, requested_questions and a safe last_batch_error. Quiz detail includes its selected scope snapshots and question chapter_id/topic_id. Question PUT optionally accepts a selected chapter/topic pair to correct an unpublished draft; arbitrary/unselected scope is rejected. Published edits remain forbidden. The updated machine-readable contract is in openapi.json.

## Teacher academic management

Teacher-only GET /api/v1/academics/management returns permitted resources, edit permissions, counts and real setup flags. POST /academics/years, /semesters, /classes, /subjects and /assignments creates teacher-scoped records; PUT on each collection/{resource_id} edits permitted records. POST /academics/{kind}/{resource_id}/archive performs guarded deactivation without deleting history. Assignment teacher identity is authenticated server-side, never a writable owner/teacher field. Dates and parent-year associations are validated; duplicate conflicts return a safe 409.

GET /academics/students supports q, class_id and offset, applying active teaching-class authorization before search/pagination; its response is {items, has_more}. Existing enrollment decision/transfer endpoints remain. Registration class discovery includes academic_year_name and only active year/class/assignment eligibility. No student data is exposed by that public metadata list.

These routes are registered in the current running API; ownership migration `4b72c8d901ef` is applied. The mandatory graphical fresh-teacher workflow passed. See [critical functional audit](critical-functional-audit.md) for the actual running/source contract comparison, response evidence and optional operations not exercised live.

## Scheduling modes

Publishing also supports `schedule_mode: "immediate"` with integer `duration_minutes` (1–1440); the backend sets authoritative opening/publication time and computes closing. For `schedule_mode: "scheduled"`, provide timezone-aware `opens_at` and `duration_minutes`; closing is calculated. Existing future `opens_at`/`closes_at` requests remain compatible. Mixing a duration and closing timestamp, or sending client timestamps for immediate mode, returns 422. Question approval, immutable publication and common student deadlines are unchanged. See [scheduling contract and browser evidence](scheduling.md).
