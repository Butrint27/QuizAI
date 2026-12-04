# PostgreSQL physical schema

The user-created `quizai` database is the only persistent application database. No database provisioning or separate test database is required. The initial empty database was inspected before migration. Initial revision: `690b6da5543c`; authentication session revision/current head: `1f65f78845a9`. There are 20 application tables plus `alembic_version`.

All application primary keys are Python-generated UUIDs. Timestamp columns use PostgreSQL TIMESTAMP WITH TIME ZONE. Database connections set UTC; UI academic dates display in Europe/Belgrade. Mutable entities have created_at (server now) and updated_at (server now, ORM on-update now). Audit and authentication sessions have created_at only. No timestamps are derived from browser clocks. Academic points use NUMERIC(10,2) / Python Decimal; accuracy uses NUMERIC(5,2).

Every foreign key uses ON DELETE RESTRICT. Relationships do not configure destructive ORM cascades. Deactivate users/classes/subjects; end an enrollment and insert a replacement to transfer students. Attempts retain the original enrollment, quiz, class and academic-period context. Quiz/topic and question title snapshots preserve the selected curriculum.

## Entity relationships

```mermaid
erDiagram
    USERS ||--o{ ENROLLMENTS : student
    USERS ||--o{ TEACHING_ASSIGNMENTS : teacher
    USERS ||--o{ AUTH_SESSIONS : authenticates
    USERS ||--o{ AUDIT_LOGS : acts
    ACADEMIC_YEARS ||--o{ SEMESTERS : contains
    ACADEMIC_YEARS ||--o{ CLASSES : contains
    SEMESTERS ||--o{ TEACHING_ASSIGNMENTS : scopes
    CLASSES ||--o{ TEACHING_ASSIGNMENTS : hosts
    SUBJECTS ||--o{ TEACHING_ASSIGNMENTS : teaches
    CLASSES ||--o{ ENROLLMENTS : holds
    SUBJECTS ||--o{ CHAPTERS : contains
    CHAPTERS ||--o{ LEARNING_TOPICS : contains
    CHAPTERS ||--o{ CURRICULUM_PROGRESS : tracks
    LEARNING_TOPICS |o--o{ CURRICULUM_PROGRESS : optionally_tracks
    CLASSES ||--o{ CURRICULUM_PROGRESS : completes
    TEACHING_ASSIGNMENTS ||--o{ QUIZZES : owns
    QUIZZES ||--o{ QUIZ_TOPICS : snapshots
    QUIZZES ||--o{ QUESTIONS : contains
    QUIZZES ||--o{ AI_GENERATION_JOBS : generates
    QUESTIONS ||--|{ QUESTION_OPTIONS : offers
    QUIZZES ||--o{ ATTEMPTS : receives
    ENROLLMENTS ||--o{ ATTEMPTS : historical_context
    ATTEMPTS ||--o{ STUDENT_ANSWERS : saves
    QUESTION_OPTIONS |o--o{ STUDENT_ANSWERS : selects
    ATTEMPTS ||--o| RESULTS : finalizes
```

## Integrity and transaction boundaries

- Unique constraints prevent duplicate emails, quiz/student attempts, attempt/question answers and attempt results. Partial indexes allow one current pending/approved enrollment per student, one live generation job per quiz, one correct option per question, and one curriculum-progress record per class/scope. Separate partial indexes handle chapter-only versus topic-specific rows without NULL uniqueness loopholes.
- Composite foreign keys enforce matching class/year and semester/year assignments; quiz/teacher/class/subject/period agreement with the assignment; class agreement between quiz and historical enrollment; question/attempt quiz agreement; option/question agreement; subject/chapter/topic curriculum agreement.
- PostgreSQL CHECK constraints enforce supported states, positive and bounded points/counts, option positions 0–3, date ordering, approval/completion/lease fields and result count totals. The definitions are listed below.
- Publication trigger verifies the exact requested count, teacher approval, four options and one correct answer per question. Content triggers serialize edits against publication and reject changes to published questions, options and scope snapshots. Quiz configuration and schedules are immutable after publication.
- Answer trigger locks the attempt, checks actual PostgreSQL clock time and status, rejects writes outside the common schedule or after submission, preserves answer identity, and increments revision. Composite foreign keys prevent cross-question or cross-quiz references.
- Services additionally enforce user roles, account status, teacher assignment ownership, completed curriculum selection, allowed lifecycle transitions, student eligibility, server-authoritative attempt deadlines and expected answer revisions. Cross-row role checks are not ordinary CHECK constraints. Student answer/result serializers deliberately exclude correctness and explanations.
- Application writers lock quiz then attempt for critical state changes. Generation uses SKIP LOCKED claiming with leases and at most three claims; no transaction remains open during inference. Completion checks the owner and draft revision before saving. Finalization locks a quiz, computes all saved-at-deadline answers with Decimal, creates one result per attempt and closes the assessment in one transaction. Unique keys and state guards make retries safe.
- Result queries, exports, summaries and assessment reports require the owning teacher or the student owner and a closed quiz past its deadline with released results. Early submission does not compute or release scores. Cancelled assessments are not finalized or silently scored.
- The per-operation session commits on success, rolls back on any exception and always closes. Integrity errors become safe 409 conflicts; connection/other SQL failures become safe 503 errors. Parameters and driver exceptions are never returned to clients.

## Verification

Initialization holds a PostgreSQL advisory transaction lock, checks the actual database identity, rejects unexpected or unversioned public tables, applies Alembic revisions, and verifies the schema before commit. Repeating initialization does not recreate tables or reset data. Ordinary server startup never migrates. Destructive downgrades are disabled.

Read-only verification compares model metadata against live columns, types, defaults, nullability, foreign keys, unique constraints and indexes; checks primary keys and exact PostgreSQL CHECK definitions; and verifies guard definitions and enabled triggers against the reviewed schema_integrity.json manifest. The manifest is an engineering baseline, not a file regenerated during application startup. PostgreSQL major-version upgrades or legitimate constraint/trigger changes require a reviewed migration and baseline update.

The checks establish schema and connectivity, not concurrent runtime correctness. No destructive fixtures, SQLite substitutions or resets are used. The later explicitly authorized development workflow intentionally retained clearly labelled fictional records in quizai; routine unit/read-only tests do not create them. Concurrent-worker and full two-student real-service acceptance remain unverified without safely isolated workflow execution.

## Tables, columns, defaults, constraints and indexes

`—` in the default column means the caller must provide a value, or NULL is allowed. A UUID identity uses Python uuid4; timestamps and SQL defaults are shown explicitly. Foreign key details list local and referenced columns. Index SQL shows partial/expression definitions and unique flags. PostgreSQL automatically indexes primary and unique keys; additional indexes support common teacher/class, deadline, student, worker-claim and audit queries. Composite keys beginning with a parent ID also support lookups by that parent. Less frequent curriculum reference/deletion checks may scan their referencing table; indexes are not added for every FK indiscriminately.

### academic_years

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| name | VARCHAR(50) | no | — |
| starts_on | DATE | no | — |
| ends_on | DATE | no | — |
| is_active | BOOLEAN | no | true |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_academic_years_date_range`: CHECK ends_on > starts_on
- `pk_academic_years`: PrimaryKeyConstraint (id)
- `uq_academic_years_name`: UniqueConstraint (name)

### subjects

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| name | VARCHAR(100) | no | — |
| description | TEXT | yes | — |
| is_active | BOOLEAN | no | true |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `pk_subjects`: PrimaryKeyConstraint (id)
- `uq_subjects_name`: UniqueConstraint (name)

### users

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| first_name | VARCHAR(100) | no | — |
| last_name | VARCHAR(100) | no | — |
| email | VARCHAR(254) | no | — |
| password_hash | VARCHAR(255) | no | — |
| role | VARCHAR(16) | no | — |
| is_active | BOOLEAN | no | true |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_users_names`: CHECK length(btrim(first_name)) > 0 AND length(btrim(last_name)) > 0
- `ck_users_normalized_email`: CHECK email = lower(btrim(email)) AND position('@' in email) > 1
- `ck_users_role`: CHECK role IN ('teacher', 'student')
- `pk_users`: PrimaryKeyConstraint (id)
- `uq_users_email`: UniqueConstraint (email)

### audit_logs

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| actor_id | UUID | yes | — |
| action | VARCHAR(80) | no | — |
| resource_type | VARCHAR(80) | no | — |
| resource_id | UUID | no | — |
| details | JSONB | no | '{}'::jsonb |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| id | UUID | no | Python uuid4 |

Constraints:

- `fk_audit_logs_actor_id_users`: FOREIGN KEY (actor_id) → users.id; ON DELETE RESTRICT
- `pk_audit_logs`: PrimaryKeyConstraint (id)

Additional indexes:

- `CREATE INDEX ix_audit_logs_actor ON audit_logs (actor_id, created_at)`
- `CREATE INDEX ix_audit_logs_resource ON audit_logs (resource_type, resource_id, created_at)`

### auth_sessions

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| user_id | UUID | no | — |
| csrf_hash | VARCHAR(64) | no | — |
| expires_at | TIMESTAMP WITH TIME ZONE | no | — |
| revoked_at | TIMESTAMP WITH TIME ZONE | yes | — |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| id | UUID | no | Python uuid4 |

Constraints:

- `fk_auth_sessions_user_id_users`: FOREIGN KEY (user_id) → users.id; ON DELETE RESTRICT
- `pk_auth_sessions`: PrimaryKeyConstraint (id)

Additional indexes:

- `CREATE INDEX ix_auth_sessions_user_expiry ON auth_sessions (user_id, expires_at)`

### chapters

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| subject_id | UUID | no | — |
| title | VARCHAR(255) | no | — |
| description | TEXT | yes | — |
| position | INTEGER | no | — |
| is_active | BOOLEAN | no | true |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_chapters_position`: CHECK position >= 0
- `fk_chapters_subject_id_subjects`: FOREIGN KEY (subject_id) → subjects.id; ON DELETE RESTRICT
- `pk_chapters`: PrimaryKeyConstraint (id)
- `uq_chapters_id_subject_id`: UniqueConstraint (id, subject_id)
- `uq_chapters_subject_id_position`: UniqueConstraint (subject_id, position)

### classes

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| academic_year_id | UUID | no | — |
| name | VARCHAR(50) | no | — |
| grade_level | INTEGER | no | — |
| is_active | BOOLEAN | no | true |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_classes_grade_level`: CHECK grade_level BETWEEN 9 AND 12
- `fk_classes_academic_year_id_academic_years`: FOREIGN KEY (academic_year_id) → academic_years.id; ON DELETE RESTRICT
- `pk_classes`: PrimaryKeyConstraint (id)
- `uq_classes_academic_year_id_name`: UniqueConstraint (academic_year_id, name)
- `uq_classes_id_academic_year_id`: UniqueConstraint (id, academic_year_id)

### semesters

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| academic_year_id | UUID | no | — |
| name | VARCHAR(50) | no | — |
| starts_on | DATE | no | — |
| ends_on | DATE | no | — |
| is_active | BOOLEAN | no | true |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_semesters_date_range`: CHECK ends_on > starts_on
- `fk_semesters_academic_year_id_academic_years`: FOREIGN KEY (academic_year_id) → academic_years.id; ON DELETE RESTRICT
- `pk_semesters`: PrimaryKeyConstraint (id)
- `uq_semesters_academic_year_id_name`: UniqueConstraint (academic_year_id, name)
- `uq_semesters_id_academic_year_id`: UniqueConstraint (id, academic_year_id)

### enrollments

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| student_id | UUID | no | — |
| class_id | UUID | no | — |
| status | VARCHAR(16) | no | pending |
| approved_by_id | UUID | yes | — |
| approved_at | TIMESTAMP WITH TIME ZONE | yes | — |
| ended_at | TIMESTAMP WITH TIME ZONE | yes | — |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_enrollments_approval`: CHECK status <> 'approved' OR (approved_by_id IS NOT NULL AND approved_at IS NOT NULL)
- `ck_enrollments_end_date`: CHECK ended_at IS NULL OR ended_at >= created_at
- `ck_enrollments_status`: CHECK status IN ('pending', 'approved', 'rejected', 'transferred', 'withdrawn')
- `fk_enrollments_approved_by_id_users`: FOREIGN KEY (approved_by_id) → users.id; ON DELETE RESTRICT
- `fk_enrollments_class_id_classes`: FOREIGN KEY (class_id) → classes.id; ON DELETE RESTRICT
- `fk_enrollments_student_id_users`: FOREIGN KEY (student_id) → users.id; ON DELETE RESTRICT
- `pk_enrollments`: PrimaryKeyConstraint (id)
- `uq_enrollments_id_student_id_class_id`: UniqueConstraint (id, student_id, class_id)

Additional indexes:

- `CREATE INDEX ix_enrollments_class_status ON enrollments (class_id, status)`
- `CREATE UNIQUE INDEX uq_enrollments_current_student ON enrollments (student_id) WHERE status IN ('pending', 'approved')`

### learning_topics

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| chapter_id | UUID | no | — |
| title | VARCHAR(255) | no | — |
| description | TEXT | yes | — |
| position | INTEGER | no | — |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_learning_topics_position`: CHECK position >= 0
- `fk_learning_topics_chapter_id_chapters`: FOREIGN KEY (chapter_id) → chapters.id; ON DELETE RESTRICT
- `pk_learning_topics`: PrimaryKeyConstraint (id)
- `uq_learning_topics_chapter_id_position`: UniqueConstraint (chapter_id, position)
- `uq_learning_topics_id_chapter_id`: UniqueConstraint (id, chapter_id)

### teaching_assignments

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| teacher_id | UUID | no | — |
| class_id | UUID | no | — |
| subject_id | UUID | no | — |
| academic_year_id | UUID | no | — |
| semester_id | UUID | no | — |
| is_active | BOOLEAN | no | true |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `fk_teaching_assignments_class_id_academic_year_id_classes`: FOREIGN KEY (class_id, academic_year_id) → classes.id, classes.academic_year_id; ON DELETE RESTRICT
- `fk_teaching_assignments_semester_id_academic_year_id_semesters`: FOREIGN KEY (semester_id, academic_year_id) → semesters.id, semesters.academic_year_id; ON DELETE RESTRICT
- `fk_teaching_assignments_subject_id_subjects`: FOREIGN KEY (subject_id) → subjects.id; ON DELETE RESTRICT
- `fk_teaching_assignments_teacher_id_users`: FOREIGN KEY (teacher_id) → users.id; ON DELETE RESTRICT
- `pk_teaching_assignments`: PrimaryKeyConstraint (id)
- `uq_teaching_assignments_id_teacher_id_class_id_subject_id_academic_year_id_semester_id`: UniqueConstraint (id, teacher_id, class_id, subject_id, academic_year_id, semester_id)
- `uq_teaching_assignments_teacher_id_class_id_subject_id_semester_id`: UniqueConstraint (teacher_id, class_id, subject_id, semester_id)

Additional indexes:

- `CREATE INDEX ix_teaching_assignments_class_subject ON teaching_assignments (class_id, subject_id)`
- `CREATE INDEX ix_teaching_assignments_semester ON teaching_assignments (semester_id)`

### curriculum_progress

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| class_id | UUID | no | — |
| subject_id | UUID | no | — |
| chapter_id | UUID | no | — |
| topic_id | UUID | yes | — |
| teacher_id | UUID | no | — |
| is_completed | BOOLEAN | no | false |
| completed_at | TIMESTAMP WITH TIME ZONE | yes | — |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_curriculum_progress_completion`: CHECK (is_completed AND completed_at IS NOT NULL) OR (NOT is_completed AND completed_at IS NULL)
- `fk_curriculum_progress_chapter_id_subject_id_chapters`: FOREIGN KEY (chapter_id, subject_id) → chapters.id, chapters.subject_id; ON DELETE RESTRICT
- `fk_curriculum_progress_class_id_classes`: FOREIGN KEY (class_id) → classes.id; ON DELETE RESTRICT
- `fk_curriculum_progress_teacher_id_users`: FOREIGN KEY (teacher_id) → users.id; ON DELETE RESTRICT
- `fk_curriculum_progress_topic_id_chapter_id_learning_topics`: FOREIGN KEY (topic_id, chapter_id) → learning_topics.id, learning_topics.chapter_id; ON DELETE RESTRICT
- `pk_curriculum_progress`: PrimaryKeyConstraint (id)

Additional indexes:

- `CREATE INDEX ix_curriculum_progress_teacher ON curriculum_progress (teacher_id)`
- `CREATE UNIQUE INDEX uq_curriculum_progress_chapter ON curriculum_progress (class_id, subject_id, chapter_id) WHERE topic_id IS NULL`
- `CREATE UNIQUE INDEX uq_curriculum_progress_topic ON curriculum_progress (class_id, subject_id, topic_id) WHERE topic_id IS NOT NULL`

### quizzes

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| assignment_id | UUID | no | — |
| teacher_id | UUID | no | — |
| class_id | UUID | no | — |
| subject_id | UUID | no | — |
| academic_year_id | UUID | no | — |
| semester_id | UUID | no | — |
| title | VARCHAR(255) | no | — |
| description | TEXT | yes | — |
| difficulty | VARCHAR(16) | no | mixed |
| language | VARCHAR(2) | no | en |
| question_count | INTEGER | no | — |
| max_points | NUMERIC(10, 2) | no | — |
| opens_at | TIMESTAMP WITH TIME ZONE | yes | — |
| closes_at | TIMESTAMP WITH TIME ZONE | yes | — |
| status | VARCHAR(16) | no | draft |
| published_at | TIMESTAMP WITH TIME ZONE | yes | — |
| finalized_at | TIMESTAMP WITH TIME ZONE | yes | — |
| cancelled_at | TIMESTAMP WITH TIME ZONE | yes | — |
| cancellation_reason | VARCHAR(500) | yes | — |
| draft_revision | INTEGER | no | 0 |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_quizzes_cancellation`: CHECK status <> 'cancelled' OR cancelled_at IS NOT NULL
- `ck_quizzes_difficulty`: CHECK difficulty IN ('easy','medium','hard','mixed')
- `ck_quizzes_draft_revision`: CHECK draft_revision >= 0
- `ck_quizzes_language`: CHECK language IN ('en','sq')
- `ck_quizzes_max_points`: CHECK max_points > 0 AND max_points <= 10000
- `ck_quizzes_published_schedule`: CHECK status NOT IN ('scheduled','active','finalizing','closed') OR (published_at IS NOT NULL AND opens_at IS NOT NULL AND closes_at IS NOT NULL)
- `ck_quizzes_question_count`: CHECK question_count BETWEEN 1 AND 30
- `ck_quizzes_schedule`: CHECK (opens_at IS NULL AND closes_at IS NULL) OR (opens_at IS NOT NULL AND closes_at IS NOT NULL AND closes_at > opens_at)
- `ck_quizzes_status`: CHECK status IN ('draft','generating','under_review','scheduled','active','finalizing','closed','cancelled')
- `fk_quizzes_assignment_id_teacher_id_class_id_subject_id_academic_year_id_semester_id_teaching_assignments`: FOREIGN KEY (assignment_id, teacher_id, class_id, subject_id, academic_year_id, semester_id) → teaching_assignments.id, teaching_assignments.teacher_id, teaching_assignments.class_id, teaching_assignments.subject_id, teaching_assignments.academic_year_id, teaching_assignments.semester_id; ON DELETE RESTRICT
- `pk_quizzes`: PrimaryKeyConstraint (id)
- `uq_quizzes_id_class_id`: UniqueConstraint (id, class_id)
- `uq_quizzes_id_subject_id`: UniqueConstraint (id, subject_id)

Additional indexes:

- `CREATE INDEX ix_quizzes_assignment ON quizzes (assignment_id)`
- `CREATE INDEX ix_quizzes_class_subject ON quizzes (class_id, subject_id)`
- `CREATE INDEX ix_quizzes_opens ON quizzes (opens_at)`
- `CREATE INDEX ix_quizzes_period ON quizzes (academic_year_id, semester_id)`
- `CREATE INDEX ix_quizzes_status_closes ON quizzes (status, closes_at)`
- `CREATE INDEX ix_quizzes_teacher_status ON quizzes (teacher_id, status)`

### ai_generation_jobs

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| quiz_id | UUID | no | — |
| requested_by_id | UUID | no | — |
| configuration | JSONB | no | — |
| model_name | VARCHAR(100) | no | — |
| status | VARCHAR(16) | no | pending |
| retry_count | INTEGER | no | 0 |
| draft_revision | INTEGER | no | — |
| worker_id | VARCHAR(100) | yes | — |
| lease_expires_at | TIMESTAMP WITH TIME ZONE | yes | — |
| started_at | TIMESTAMP WITH TIME ZONE | yes | — |
| completed_at | TIMESTAMP WITH TIME ZONE | yes | — |
| failure_code | VARCHAR(80) | yes | — |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_ai_generation_jobs_lease`: CHECK status <> 'running' OR (worker_id IS NOT NULL AND lease_expires_at IS NOT NULL AND started_at IS NOT NULL)
- `ck_ai_generation_jobs_retry_revision`: CHECK retry_count BETWEEN 0 AND 3 AND draft_revision >= 0
- `ck_ai_generation_jobs_status`: CHECK status IN ('pending','running','completed','failed','cancelled')
- `fk_ai_generation_jobs_quiz_id_quizzes`: FOREIGN KEY (quiz_id) → quizzes.id; ON DELETE RESTRICT
- `fk_ai_generation_jobs_requested_by_id_users`: FOREIGN KEY (requested_by_id) → users.id; ON DELETE RESTRICT
- `pk_ai_generation_jobs`: PrimaryKeyConstraint (id)

Additional indexes:

- `CREATE INDEX ix_ai_generation_jobs_claim ON ai_generation_jobs (status, lease_expires_at, created_at)`
- `CREATE INDEX ix_ai_generation_jobs_quiz ON ai_generation_jobs (quiz_id)`
- `CREATE INDEX ix_ai_generation_jobs_teacher ON ai_generation_jobs (requested_by_id)`
- `CREATE UNIQUE INDEX uq_ai_generation_jobs_live_quiz ON ai_generation_jobs (quiz_id) WHERE status IN ('pending','running')`

### attempts

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| quiz_id | UUID | no | — |
| student_id | UUID | no | — |
| class_id | UUID | no | — |
| enrollment_id | UUID | no | — |
| status | VARCHAR(16) | no | in_progress |
| started_at | TIMESTAMP WITH TIME ZONE | no | now() |
| deadline_at | TIMESTAMP WITH TIME ZONE | no | — |
| submitted_at | TIMESTAMP WITH TIME ZONE | yes | — |
| finalized_at | TIMESTAMP WITH TIME ZONE | yes | — |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_attempts_deadline`: CHECK deadline_at > started_at
- `ck_attempts_finalization`: CHECK status <> 'finalized' OR finalized_at IS NOT NULL
- `ck_attempts_status`: CHECK status IN ('in_progress','submitted','finalized')
- `ck_attempts_submission`: CHECK status = 'in_progress' OR submitted_at IS NOT NULL
- `ck_attempts_submission_time`: CHECK submitted_at IS NULL OR submitted_at >= started_at
- `fk_attempts_enrollment_id_student_id_class_id_enrollments`: FOREIGN KEY (enrollment_id, student_id, class_id) → enrollments.id, enrollments.student_id, enrollments.class_id; ON DELETE RESTRICT
- `fk_attempts_quiz_id_class_id_quizzes`: FOREIGN KEY (quiz_id, class_id) → quizzes.id, quizzes.class_id; ON DELETE RESTRICT
- `pk_attempts`: PrimaryKeyConstraint (id)
- `uq_attempts_id_quiz_id`: UniqueConstraint (id, quiz_id)
- `uq_attempts_quiz_id_student_id`: UniqueConstraint (quiz_id, student_id)

Additional indexes:

- `CREATE INDEX ix_attempts_enrollment ON attempts (enrollment_id)`
- `CREATE INDEX ix_attempts_status_deadline ON attempts (status, deadline_at)`
- `CREATE INDEX ix_attempts_student ON attempts (student_id)`

### questions

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| quiz_id | UUID | no | — |
| subject_id | UUID | no | — |
| chapter_id | UUID | no | — |
| topic_id | UUID | yes | — |
| chapter_title | VARCHAR(255) | no | — |
| topic_title | VARCHAR(255) | yes | — |
| text | TEXT | no | — |
| explanation | TEXT | no | — |
| difficulty | VARCHAR(16) | no | — |
| position | INTEGER | no | — |
| is_approved | BOOLEAN | no | false |
| generation_metadata | JSONB | no | '{}'::jsonb |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_questions_content`: CHECK length(btrim(text)) > 0 AND length(btrim(explanation)) > 0
- `ck_questions_difficulty`: CHECK difficulty IN ('easy','medium','hard')
- `ck_questions_position`: CHECK position >= 0
- `fk_questions_chapter_id_subject_id_chapters`: FOREIGN KEY (chapter_id, subject_id) → chapters.id, chapters.subject_id; ON DELETE RESTRICT
- `fk_questions_quiz_id_subject_id_quizzes`: FOREIGN KEY (quiz_id, subject_id) → quizzes.id, quizzes.subject_id; ON DELETE RESTRICT
- `fk_questions_topic_id_chapter_id_learning_topics`: FOREIGN KEY (topic_id, chapter_id) → learning_topics.id, learning_topics.chapter_id; ON DELETE RESTRICT
- `pk_questions`: PrimaryKeyConstraint (id)
- `uq_questions_id_quiz_id`: UniqueConstraint (id, quiz_id)
- `uq_questions_quiz_id_position`: UniqueConstraint (quiz_id, position)

### quiz_topics

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| quiz_id | UUID | no | — |
| subject_id | UUID | no | — |
| chapter_id | UUID | no | — |
| topic_id | UUID | yes | — |
| chapter_title | VARCHAR(255) | no | — |
| topic_title | VARCHAR(255) | yes | — |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `fk_quiz_topics_chapter_id_subject_id_chapters`: FOREIGN KEY (chapter_id, subject_id) → chapters.id, chapters.subject_id; ON DELETE RESTRICT
- `fk_quiz_topics_quiz_id_subject_id_quizzes`: FOREIGN KEY (quiz_id, subject_id) → quizzes.id, quizzes.subject_id; ON DELETE RESTRICT
- `fk_quiz_topics_topic_id_chapter_id_learning_topics`: FOREIGN KEY (topic_id, chapter_id) → learning_topics.id, learning_topics.chapter_id; ON DELETE RESTRICT
- `pk_quiz_topics`: PrimaryKeyConstraint (id)

Additional indexes:

- `CREATE UNIQUE INDEX uq_quiz_topics_chapter ON quiz_topics (quiz_id, chapter_id) WHERE topic_id IS NULL`
- `CREATE UNIQUE INDEX uq_quiz_topics_topic ON quiz_topics (quiz_id, topic_id) WHERE topic_id IS NOT NULL`

### question_options

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| question_id | UUID | no | — |
| text | TEXT | no | — |
| position | INTEGER | no | — |
| is_correct | BOOLEAN | no | false |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_question_options_content`: CHECK length(btrim(text)) > 0
- `ck_question_options_position`: CHECK position BETWEEN 0 AND 3
- `fk_question_options_question_id_questions`: FOREIGN KEY (question_id) → questions.id; ON DELETE RESTRICT
- `pk_question_options`: PrimaryKeyConstraint (id)
- `uq_question_options_id_question_id`: UniqueConstraint (id, question_id)
- `uq_question_options_question_id_position`: UniqueConstraint (question_id, position)

Additional indexes:

- `CREATE UNIQUE INDEX uq_question_options_correct ON question_options (question_id) WHERE is_correct`
- `CREATE UNIQUE INDEX uq_question_options_normalized_text ON question_options (question_id, lower(btrim(text)))`

### results

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| attempt_id | UUID | no | — |
| total_questions | INTEGER | no | — |
| correct_count | INTEGER | no | — |
| incorrect_count | INTEGER | no | — |
| unanswered_count | INTEGER | no | — |
| accuracy | NUMERIC(5, 2) | no | — |
| max_points | NUMERIC(10, 2) | no | — |
| earned_points | NUMERIC(10, 2) | no | — |
| calculated_at | TIMESTAMP WITH TIME ZONE | no | now() |
| released_at | TIMESTAMP WITH TIME ZONE | yes | — |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_results_accuracy`: CHECK accuracy BETWEEN 0 AND 100
- `ck_results_count_total`: CHECK correct_count + incorrect_count + unanswered_count = total_questions
- `ck_results_counts`: CHECK total_questions > 0 AND correct_count >= 0 AND incorrect_count >= 0 AND unanswered_count >= 0
- `ck_results_points`: CHECK max_points > 0 AND earned_points >= 0 AND earned_points <= max_points
- `ck_results_release_time`: CHECK released_at IS NULL OR released_at >= calculated_at
- `fk_results_attempt_id_attempts`: FOREIGN KEY (attempt_id) → attempts.id; ON DELETE RESTRICT
- `pk_results`: PrimaryKeyConstraint (id)
- `uq_results_attempt_id`: UniqueConstraint (attempt_id)

Additional indexes:

- `CREATE INDEX ix_results_released ON results (released_at)`

### student_answers

| Column | PostgreSQL type | Nullable | Default |
|---|---|---|---|
| attempt_id | UUID | no | — |
| quiz_id | UUID | no | — |
| question_id | UUID | no | — |
| selected_option_id | UUID | yes | — |
| saved_at | TIMESTAMP WITH TIME ZONE | no | now() |
| revision | INTEGER | no | 1 |
| id | UUID | no | Python uuid4 |
| created_at | TIMESTAMP WITH TIME ZONE | no | now() |
| updated_at | TIMESTAMP WITH TIME ZONE | no | now() |

Constraints:

- `ck_student_answers_revision`: CHECK revision >= 1
- `fk_student_answers_attempt_id_quiz_id_attempts`: FOREIGN KEY (attempt_id, quiz_id) → attempts.id, attempts.quiz_id; ON DELETE RESTRICT
- `fk_student_answers_question_id_quiz_id_questions`: FOREIGN KEY (question_id, quiz_id) → questions.id, questions.quiz_id; ON DELETE RESTRICT
- `fk_student_answers_selected_option_id_question_id_question_options`: FOREIGN KEY (selected_option_id, question_id) → question_options.id, question_options.question_id; ON DELETE RESTRICT
- `pk_student_answers`: PrimaryKeyConstraint (id)
- `uq_student_answers_attempt_id_question_id`: UniqueConstraint (attempt_id, question_id)

Additional indexes:

- `CREATE INDEX ix_student_answers_option ON student_answers (selected_option_id)`
- `CREATE INDEX ix_student_answers_question ON student_answers (question_id)`

## Applied teacher-ownership migration

The third revision, 4b72c8d901ef (parent 1f65f78845a9), adds nullable creator ownership to academic_years/semesters/classes/subjects and per-creator year/subject name uniqueness while retaining legacy NULL-owner uniqueness. It was applied during the critical corrective audit; `alembic current` reports this revision at head and `alembic check` reports no drift. No existing rows are claimed, backfilled or deleted; the registry remains 20 tables. [Exact SQL](verification/teacher-functional/ownership-migration.sql), [rationale and acceptance status](teacher-functional-audit.md).
