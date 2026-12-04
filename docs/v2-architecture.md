# QuizAI V2 architecture

Modular FastAPI monolith with SQLAlchemy/PostgreSQL, React/TypeScript/Vite and TanStack Query. Only teacher and student roles. Shared academic years, classrooms and subjects; resource managers/classroom owners are permissions, not additional roles. Assignment approval governs curriculum/assessment and private subject gradebook access. Classroom ownership never grants another teacher's grades.

A Quiz owns reviewed content; QuizSession owns each publication/retake schedule and frozen grading policy. SessionParticipant preserves class roster/missing/excused history; Attempt stores its one immutable calculated result. GradeCorrection is a separate auditable record and does not alter original answers or grades. Enrollment allows one approved and one pending request per student/year so a pending transfer does not remove current access.

Backend transactions commit before HTTP responses. One bounded lifespan generation task and one deadline task run inside the single development API process; PostgreSQL locking prevents duplicate claims. No Redis, distributed service, separate worker terminals or cloud AI. Ollama IO must be asynchronous and cancellable. Immediate individual result release is mandatory in V2.

Existing implementation/configuration is preserved in archive/v1-before-v2; old docs/evidence are V1 history. No V1 migration chain will initialize V2. Public schema was confirmed empty before writing the new baseline.

Timezone note: Europe/Pristina is the requested display label but is not a tzdb identifier on this system. Centralized timestamp formatting uses Europe/Belgrade rules for that label, including DST, while storing UTC. No invented UTC offset is used.

## Implemented module boundaries

- `auth`: registration, cookie JWT sessions, CSRF, account lifecycle.
- `academics`: shared resources, ownership, teaching requests and enrollment/transfer transactions.
- `curriculum`: assignment-scoped covered chapters/topics and history-safe archive/restore.
- `assessments`: approved content, publication snapshots, roster eligibility and controlled session lifecycle.
- `attempts`: server deadline, revisioned answers, irreversible scoring and whitelist-based result release.
- `grading`: policies, append-only correction projection, authorized ledger/CSV, course totals and provisional GPA.
- `ai`: validated English generation, persistent bounded jobs and cancellable asynchronous Ollama requests.
- `audit`: actor/resource/reason records. No credentials or student data in model prompts.

Generation runs carry `(job_id, attempt_number)`. Only a matching running claim can checkpoint, save output or fail. `queued` is never a valid running state. This prevents an old cancelled HTTP request from writing into a quickly retried job. A single lifespan worker serializes local inference; successful questions commit individually, so interruption preserves progress. Startup marks interrupted running jobs recoverable; queued jobs remain queued. Database interruptions retry persistence before claiming more work.

Publication derives the authorized assignment from classroom/subject/semester and locks the classroom before taking the eligible roster. The historical participant ledger and the current enrollment check have distinct responsibilities: preserve assigned/submitted history, and authorize entry/writes now. New enrollment approval adds participants to currently available/future sessions. A transfer never rewrites an old attempt or grade.

Published question/scoring content is frozen at publication, which is stricter than the required freeze at opening. Unopened sessions remain safely reschedulable/cancellable; duplication provides a reviewed draft for content changes. This avoids a scheduled session opening while newly edited questions await approval.

Reports use a shared effective-grade projection. Original automated scores stay on Attempt; corrections preserve the prior effective projection, actor, timestamp, reason and feedback. Reports batch-load attempts/corrections and reuse session context. Ledger pages return 100 entries; CSV exports include all authorized matching entries. Large-school load/performance is not established by local functional acceptance.
