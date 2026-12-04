# Development server ownership

- The user starts and stops the frontend and backend manually. Keep their normal startup commands in the foreground so Ctrl+C terminates the foreground server and its children.
- Do not create QuizAI background services, enable automatic restart, or use `nohup`/detached server launches.
- Reuse a user-owned running server when possible. Before stopping any listener, verify its command and repository working directory; never kill unrelated processes.
- If verification requires starting or replacing API/Vite, stop every server instance you started before handing control back. Verify ports 8000 and 5173 are free, and report their final state. Do not leave a second copy occupying a port after the user's Ctrl+C.
- PostgreSQL, Ollama and separately managed generation/finalization workers have independent lifecycles. Do not stop them as part of frontend/backend cleanup.
- `backend/scripts/verify_terminal_shutdown.py` checks both normal startup commands in real pseudo-terminals, sends terminal Ctrl+C, verifies children/ports close, and leaves both servers stopped. It requires ports 8000/5173 to be free and refuses to kill existing listeners.
