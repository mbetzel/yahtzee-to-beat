# server — FastAPI
Local playtest only (hot-seat humans + bots). REST under `/api`. In-memory games dict; no DB, no auth.
- Server is rules authority: validate every action via `engine.legal`/`engine.apply`.
- Bot seats: after each human action, loop bot turns server-side until a human is to act or game over.
- Planned routes: `POST /api/games {seats:[human|<bot>]}` · `GET /api/games/{id}` · `POST /api/games/{id}/actions`.
- Run: `uv run uvicorn server.app:app --reload` (port 8000).
