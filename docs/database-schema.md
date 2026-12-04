# V2 database schema

V2 schema is implemented and migration parity/integrity verified. See the final implementation report for the precise acceptance scope.

| Table | Responsibility |
|---|---|
| users | Teacher/student identity, normalized unique email and hashed password |
| auth_sessions | Revocable JWT sessions and CSRF token digests |
| academic_years | Shared managed year identity and dates |
| semesters | Exactly identifiers 1/2 within a year |
| classrooms | Shared class/year identity and owner permissions, grades 6–12 |
| subjects | Shared subject catalogue and manager permissions |
| teaching_assignments | Subject/class/semester teaching requests and approval |
| enrollments | Initial requests, approved membership and transfer history |
| chapters | Assignment-scoped curriculum and covered status |
| learning_topics | Chapter learning topics and coverage |
| grading_scales | Validated plus/minus threshold configurations |
| quizzes | Teacher's assessment content/configuration |
| quiz_topics | Selected curriculum and historical title snapshots |
| questions | Four distinct stable A/B/C/D options, key and explanation |
| quiz_sessions | Independent publications/retakes, deadlines and grading snapshots |
| session_participants | Historical roster and missing/excused state; justified beyond initial proposal |
| attempts | One student/session attempt with immutable calculated result |
| answers | One revisioned saved selection per attempt/question |
| grade_corrections | Append-only correction/excusal and original-result audit; justified for required corrections |
| ai_generation_jobs | Bounded durable question generation and recovery |
| audit_logs | Actor/action/time records without credentials |

Foreign keys use RESTRICT. Archive meaningful resources rather than deleting history. Composite references protect question/attempt and enrollment/class/year context. No destructive cascade of submitted records. PostgreSQL functions validate JSON option sets and grading scales. Current approved membership is unique per student/year; a separate pending-request index permits safe transfers without prematurely withdrawing the approved class. Decimal calculations determine letter boundaries by exact cross multiplication.

## Applied schema and integrity

Clean baseline `v20000000001` was applied only after inspection found the public schema empty. Follow-up V2 migrations add result/answer integrity, composite curriculum scope references, normalized question uniqueness and publication request fingerprints. Current head: `v20000000004`. No archived V1 migrations were applied, no database was recreated, and no existing valuable records were deleted.

There are 21 business tables and one Alembic version table. `questions.options`, grading thresholds, frozen session policy, correction snapshots and generation configuration use PostgreSQL JSONB. UTC `timestamptz` is used for session/attempt/answer/job timestamps; academic boundaries use dates. Monetary-style score precision is Decimal/Numeric rather than binary floating point.

Unique keys protect normalized shared class/year names, email, teacher/class/subject/semester assignment, student/session attempt and attempt/question answer. Composite foreign keys keep question scopes, session/quiz context and student/class/enrollment identity consistent. Referential actions are RESTRICT. Years create two semester rows atomically; semester number is restricted to 1 or 2 and unique per year.

Actual integrity results, counts and migration parity are in `verification/v2-phase11/database-integrity.json`. Fictional development records created through the website were retained, including archived scratch resources and append-only correction/transfer history. They are verification artifacts, not seeded production accounts.

```mermaid
erDiagram
    USER ||--o{ CLASSROOM : owns
    USER ||--o{ TEACHING_ASSIGNMENT : teaches
    CLASSROOM ||--o{ TEACHING_ASSIGNMENT : authorizes
    CLASSROOM ||--o{ ENROLLMENT : contains
    USER ||--o{ ENROLLMENT : requests
    TEACHING_ASSIGNMENT ||--o{ QUIZ : creates
    TEACHING_ASSIGNMENT ||--o{ CHAPTER : covers
    CHAPTER ||--o{ LEARNING_TOPIC : contains
    QUIZ ||--o{ QUESTION : reviews
    QUIZ ||--o{ QUIZ_SESSION : publishes
    QUIZ_SESSION ||--o{ SESSION_PARTICIPANT : targets
    ENROLLMENT ||--o{ SESSION_PARTICIPANT : records
    SESSION_PARTICIPANT ||--o| ATTEMPT : starts
    ATTEMPT ||--o{ ANSWER : saves
    SESSION_PARTICIPANT ||--o{ GRADE_CORRECTION : audits
    QUIZ ||--o{ AI_GENERATION_JOB : generates
```
