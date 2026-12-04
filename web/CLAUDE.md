# web — React + TS SPA (Vite)
Thin client: server (`/api`, see `server/CLAUDE.md`) owns rules; UI renders `to_json` state and posts actions chosen from server-provided legal moves.
- `src/api.ts` all fetch calls + types. Components in `src/ui/`. No state library unless needed.
- Images: from repo `dist/img/` (wire a copy/alias in Vite; never hand-copy).
- Dev: `uv run uvicorn server.app:app --reload` + `npm run dev` (proxy `/api` → :8000). CI: `npm run lint`, `npm run build`.
