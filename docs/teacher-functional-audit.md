# Teacher academic workflow implementation — 2026-12-03

**Current evidence:** Ownership migration `4b72c8d901ef` is applied and the mandatory fresh-teacher graphical acceptance passed against the actual application. Existing fictional-teacher compatibility also passed. See the [critical functional audit](critical-functional-audit.md) for current runtime diagnosis, 32-step evidence, 152 backend / 55 frontend tests, screenshots and explicit optional live-coverage limits. This replaces the earlier pending-migration status.

## Implementation and root cause

Academic resources originally had model/CLI support but ordinary teachers had no graphical way to create prerequisites. Assigned-class/subject reads could not bootstrap an empty teacher. The earlier CLI-prepared assessment scenario and fixture-based visual tests did not prove the missing workflow.

The implementation adds strict academic input schemas, teacher-scoped management reads, create/edit/archive services and endpoints, real management tabs/forms, dependent selectors, setup checklist/counts and paginated student filtering. Teacher identity always comes from the authenticated user. Student registration uses eligible active year/class/assignment choices with year labels. Curriculum forms reset after creation and allocate new positions safely; quiz creation uses completed topics and explicit duration. Existing question review, publishing, attempts, timing, scoring and release mechanisms remain in use.

## Ownership and database compatibility

Migration `4b72c8d901ef`, parent `1f65f78845a9`, retains initial `690b6da5543c` and all 20 application tables. [Exact offline SQL](verification/teacher-functional/ownership-migration.sql).

- Nullable creator foreign keys/indexes on academic years, semesters, classes and subjects.
- Per-creator year/subject name uniqueness; partial unique constraints preserve legacy NULL-owner names.
- No existing academic records claimed, deleted or backfilled.
- Legacy access remains restricted to prior authorized associations; legacy resources are read-only in management.
- Teachers may create assignments only for themselves and eligible resources. Owned private resources are isolated across teachers.
- Parent/date consistency, active-resource locks, duplicate conflicts and archive guards are tested.

The prior combined snapshot/migration command was rejected by automatic review and did not execute. The subsequently authorized narrow migration was applied alone during P0 correction. No broad record snapshot was performed. Current head/drift checks passed.

## Principal files

Backend: `app/modules/academics/models.py`, `schemas.py`, `management.py`, `router.py`; registration eligibility in `app/modules/auth/router.py` and `service.py`; legacy importer safeguards in `scripts/configure_academics.py`; ownership migration; academic management and route regression tests.

Frontend: `features/academics/AcademicsPage.tsx`, `GettingStarted.tsx`, `StudentsPage.tsx`, `management.ts`; routes, dashboard, curriculum, quiz creation/list/review and results links; focused unit tests. The following P0 pass additionally corrected stale-runtime mismatch, truthful loading/error/retry rendering, duplicate dashboard quick action and sidebar footer accessibility.

No production mocks or fabricated fallback data were introduced. Actual fresh academic setup used GUI forms exclusively. Optional archive/edit/transfer/cancellation branches without live coverage are explicitly listed in the current critical audit; existence of their implementations is not presented as browser acceptance.
