# Assessment scheduling — contract and verification

Intended contract (2026-12-04): `POST /api/v1/quizzes/{quiz_id}/publish` keeps the existing teacher/session/Origin/CSRF checks, editable draft lock, requested-question count and approval/content validation. No schema migration is needed.

- Immediate: `{ "schedule_mode": "immediate", "duration_minutes": 20 }`. Opening and publication timestamps come from the same backend UTC clock reading after approval checks; closing is opening plus duration. Client timestamps are forbidden in this mode.
- Later: `{ "schedule_mode": "scheduled", "opens_at": "2026-12-06T15:00:00Z", "duration_minutes": 20 }`. Opening must be timezone-aware and in the future when processed; backend computes closing. Duration is a strict integer from 1 to 1440 minutes. Ambiguous mixed duration/closing payloads are rejected.
- Compatibility: existing `{ "opens_at": "...", "closes_at": "..." }` remains valid for future scheduling, with the existing timezone/order/24-hour limit. New UI does not use manual closing timestamps.
- New UI explicitly identifies its browser timezone, displays a 24-hour opening/closing summary with timezone/UTC offset, uses a native date picker and hour/minute selects, and preserves the fixed Europe/Belgrade display convention on other pages. A shared deadline applies to all students; late entry does not grant additional time.
- Missing/invalid schedule fields return 422. Missing approved question prerequisites return 409. Authentication/authorization and existing status conventions stay unchanged. Publication remains immutable, and existing finalization/scoring/release mechanisms are unchanged.

The implementation and executed verification results follow below.

## Implemented behavior

The former seconds-enabled `datetime-local` fields and manually synchronized close field have been replaced by `ScheduleForm`. Native date inputs retain browser calendar/keyboard support; separate labelled hour (00–23) and minute (00–59) selects avoid locale-dependent 12-hour time widgets and manual seconds. Duration presets and a whole-minute numeric field support 1–1440 minutes. The close is read-only summary text calculated from opening plus duration, including date rollover.

The form displays its actual IANA browser timezone and numeric UTC offset in the summary. School-wide displays elsewhere remain Europe/Belgrade, explicitly noted alongside the scheduling timezone. Immediate mode explains that the server determines the start and shows an estimated closing date/time; the persisted opening/closing times are displayed after publication. Later mode displays exact opening and calculated closing dates/times before publishing. Impossible dates, missing fields, DST-skipped local times, elapsed starts and invalid durations disable publication with visible explanations. Submit-time and server validation also prevent stale forms from publishing an expired schedule. Missing question count, approvals, valid four-option/one-correct-answer content, and saves in progress all have explicit disabled-state explanations.

No runtime date-picker library, database migration, authorization change, scoring change or finalizer change was introduced. The existing editable-draft lock and immutable publication boundary remain in force. Old future timestamp-pair requests remain supported for existing clients/scripts.

## Actual verification — 2026-12-04

| Verification | Actual result |
|---|---|
| Firefox **140.14.0esr**, actual running Vite/FastAPI/PostgreSQL | PASS |
| Playwright Chromium **159.0.8154.6**, actual running application | PASS |
| Immediate publish in each browser | PASS: backend opening equals publication timestamp; close exactly 60 seconds later |
| Future publish in each browser | PASS: America/New_York selection converted to the expected UTC instant; close exactly 60 seconds later |
| Midnight rollover | PASS: actual browser summary shows 1 June 2030 23:45 GMT−4 → 2 June 00:30 GMT−4 for 45 minutes; backend service regression verifies the same rollover/conversion. This future midnight example was previewed, not left published for years. |
| Native calendars | PASS: Chromium native popup captured; Firefox native `DateTimePickerPanel` reported `open` after trusted picker activation. Native date entry and all actual publishes succeeded. Firefox's chrome popup is outside the normal content screenshot. The calendar probe temporarily injects and removes an activation button in the test DOM; production uses the native date input calendar icon. |
| Invalid dates/times/durations | PASS: browser incomplete/zero-duration and DST-gap cases disable publishing; invalid hours/dates and duration bounds covered by regressions and live API requests |
| Missing approval | PASS: removing approval on only the new preview question disables publish with its reason; saving approval restores it in each actual browser |
| Mobile preview | PASS: real 390px-width browser views have no document horizontal overflow; native controls and summary remain usable |
| Late student entry | PASS in four actual attempts: only **46.31s / 37.47s** remained in Firefox and **47.28s / 23.27s** in Chromium; deadline equals the original quiz close, never a fresh duration |
| Automatic closure | PASS: all four attempts were deliberately left unfinished; they became `finalized`, answer controls disappeared and result status became `released` after the real common deadline |
| Invalid publish API replay | PASS: all **11** invalid cases returned 422; preview remained unpublished |
| Complete backend unit suite | **170 passed**, zero failures/skips; one existing Starlette/httpx deprecation warning |
| Complete frontend unit suite | **61 passed**, 17 files, zero failures/skips |
| Frontend lint / TypeScript | PASS, no lint warnings after correction |
| Production frontend build | PASS |
| Ruff on changed Python code and verification tools | PASS |

Four newly labelled `QuizAI Scheduling Dev` assessment fixtures were published through the browsers. Two additional new drafts were used for calendar/mobile/approval previews and remain unpublished. Setup copied a reviewed English question into new fixture rows and used the existing fictional teacher/student and their already approved academic setup. No old quiz, academic period, class, subject, assignment, curriculum, enrollment, credential or application environment configuration was changed. This is scheduling acceptance, not an AI quality/generation test.

Automatic finalization uses the unchanged `app.workers.finalization.run_once`. The existing normal generation/finalization workers (PIDs 300619/300894) remained running. A verification poller additionally invoked the same finalizer only for the four new timed fixtures; the evidence does not attribute a successful finalization to one competing worker. The real wall clock and deadline guard were used, without clock acceleration, deadline edits, forced finalization or scoring replacement. The additional scoped poller was stopped after completion; the original workers remain running.

The initial Vite process stopped accepting connections before additional preview runs. Those runs failed navigation; Vite was restored on the approved port and both preview suites passed on rerun. Raw network evidence retains nine Firefox HMR websocket connection errors from that interruption. They are development-server connection errors, not hidden or discarded application failures. Captured API traffic has no 404/500; guest `/auth/me` 401 checks were expected. Chromium recorded no page exceptions. No temporary API systemd service was created or enabled during this task; the latest API/Vite run on their existing approved ports. Run only one API instance on port 8000.

## Evidence and repeatable checks

- [Firefox timed workflow](verification/scheduling/firefox-results.json), [Chromium timed workflow](verification/scheduling/chromium-results.json).
- [Exact late-entry/final state](verification/scheduling/late-entry-final-state.json), [11 live invalid API cases with requests/responses](verification/scheduling/invalid-publish-contract.json).
- [Firefox extra previews](verification/scheduling/firefox-preview-results.json), [Chromium extra previews](verification/scheduling/chromium-preview-results.json), [Firefox native picker state](verification/scheduling/firefox-native-picker-state.json).
- [Chromium native calendar](verification/scheduling/chromium-native-calendar.png), [Firefox midnight summary](verification/scheduling/firefox-midnight-summary-visible.png), [Chromium midnight summary](verification/scheduling/chromium-midnight-summary-visible.png), [mobile summary](verification/scheduling/chromium-mobile-summary.png), [immediate summary](verification/scheduling/firefox-immediate-summary-visible.png).
- [Firefox automatic close](verification/scheduling/firefox-immediate-automatic-close.png), [Chromium automatic close](verification/scheduling/chromium-scheduled-automatic-close.png), [raw HTTP/console observations](verification/scheduling/browser-network.json).
- [Backend output](verification/scheduling/backend-unit-results.txt), [frontend output](verification/scheduling/frontend-unit-results.txt), [build output](verification/scheduling/production-build.txt).

The replayable browser programs are `frontend/tests/browser/scheduling_acceptance.py` (`firefox` / `chromium`, optional `--preview`), `scheduling_contract.py` (11 invalid API requests/assertions), `prepare_scheduling.py` (new fixtures only), and `scheduling_worker.py` (the scoped unchanged finalizer). Chromium/Playwright testing tooling was isolated under `/tmp/quizai-browser-tools` and `/tmp/quizai-browsers`; no application package manifest was changed. Firefox uses its installed native Marionette protocol. No Postman CLI was available; the saved local request/response replay and browser assertions provide the rerunnable contract evidence without adding an unrelated external workspace.

From the repository root, with the current API/Vite available:

```bash
# Read-only/negative API replay; does not publish a valid draft:
backend/.venv/bin/python frontend/tests/browser/scheduling_contract.py

# Recheck calendar, summary, approval and responsive behavior on existing preview drafts:
PYTHONPATH=/tmp/quizai-browser-tools PLAYWRIGHT_BROWSERS_PATH=/tmp/quizai-browsers \
  backend/.venv/bin/python frontend/tests/browser/scheduling_acceptance.py firefox --preview
PYTHONPATH=/tmp/quizai-browser-tools PLAYWRIGHT_BROWSERS_PATH=/tmp/quizai-browsers \
  backend/.venv/bin/python frontend/tests/browser/scheduling_acceptance.py chromium --preview
```

Repeating the timed publishing workflow requires **new** fixture drafts: explicitly run `prepare_scheduling.py --new-run`, start `scheduling_worker.py` in another terminal, then run each browser without `--preview`. This adds six new clearly labelled assessments and must not be run merely to start QuizAI. Private verification state remains ignored with mode 0600. Stop the scoped worker after the run. Headless native-browser testing was performed; no screen-reader audit, Safari test or physical mobile-device test is claimed.

## Changed files

Backend: `app/modules/quizzes/schemas.py`, `service.py`, new `tests/unit/test_scheduling.py`. Frontend: `ReviewQuizPage.tsx`, its focused test, new `ScheduleForm.tsx`, `ScheduleForm.test.tsx`, `scheduling.ts`, and scoped scheduling styles in `index.css`. Documentation: `docs/openapi.json`, `docs/api.md`, this report, README and the current-status note. The browser/contract/fixture/worker programs and evidence above are new verification artifacts. Existing unrelated working-tree changes were retained; no commit or push was made.
