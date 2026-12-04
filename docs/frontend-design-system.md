# QuizAI V2 frontend design system

The V2 interface uses the existing indigo/slate palette and system fonts. Primary actions use indigo (`#6366f1`), hover `#4f46e5`, navigation slate `#0f172a`, page surface `#f8fafc`, content white, borders `#e2e8f0`. Correct and incorrect answers use green/red plus explicit text, never color alone.

`frontend/src/styles/index.css` defines layout and tokens. Shared `components/ui` primitives provide labeled inputs, selects, text areas, buttons, cards, error/loading/empty states, pagination and native modal dialogs. The native dialog supplies focus trapping and Escape behavior. The workspace supplies a skip link, active route indication and collapsible mobile navigation. Tables scroll inside labeled regions rather than enlarging the page.

Teacher navigation: Dashboard, Classrooms, Students, Subjects, Quizzes, Gradebook, Settings. Student navigation: Dashboard, My Subjects, My Quizzes, My Grades, My Profile. No Environment feature exists. Application `.env` and `import.meta.env` configuration remain separate and necessary.

Scheduling uses two explicit modes, the native accessible date input, separate 24-hour hour/minute selects, presets/custom whole-minute duration and a calculated summary. The backend authoritatively opens immediate sessions and validates semester limits. Publication explains missing prerequisites. `Europe/Pristina` is the requested display label; `Europe/Belgrade` supplies the regional IANA timezone rules because Pristina is not a timezone identifier installed in tzdata.

React Query owns server state and per-account cache keys. Authentication clears caches across identity changes. Forms use HTML validation and RHF/Zod where appropriate; all business rules are enforced again by FastAPI. No grade is calculated in the browser. Autosave clearly distinguishes pending, failed and server-confirmed answers. An offline notice explains the continuing server deadline. Result pages show original automated scores, effective corrections and answer explanations separately.

Browser evidence is under `docs/verification/v2-phase*`; historical V1 screenshots do not establish V2 behavior. The final verification report records tested browsers/viewports and any remaining limits.
