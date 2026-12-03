# QuizAI frontend

React + TypeScript, Vite and Tailwind CSS v4. Use the existing installed dependencies and run `npm run dev` from this directory. Vite uses http://localhost:5173 with a strict port; the existing private .env configures the public API URL http://localhost:8000/api/v1.

The complete application also requires FastAPI and the generation/finalization workers. See the [repository startup instructions](../README.md#starting-the-application-from-fresh-terminals) and [final readiness report](../docs/final-readiness.md).

Run isolated unit tests with `npm test`. The final verification does not rerun builds, lint, integration tests or browser automation. No additional dependencies or frontend design changes are required.
