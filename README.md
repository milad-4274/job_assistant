# Job Application Tailor

Local-first resume and cover-letter tailoring with evidence links, deterministic policy guards, and explicit approval gates.

## Quick start

1. Review `.env` (it is prefilled with safe local Docker defaults); copy `.env.example` over it if you need to reset it.
2. Start Docker Desktop, then run `docker compose up --build`.
3. Open http://localhost:5173. The API docs are at http://localhost:8000/docs.

The initial profile is pasted into the app and stored as an immutable version. Paste a job description, inspect its explainable match report, approve selected resume changes, then approve the cover brief. PDFs are rendered only after these gates. Artifacts persist in `data/artifacts`.

## Enable OpenAI tailoring

1. Create an API key in the [OpenAI API dashboard](https://platform.openai.com/api-keys).
2. Set `OPENAI_API_KEY=...` in the local `.env` file. Do not put this key in `web/`, source code, or a committed file.
3. Restart the backend: `docker compose up -d --build backend`.

With the key present, the backend uses OpenAI Structured Outputs for job analysis, resume proposals, and the cover letter. Without it, matching retains a deterministic local fallback, while cover-letter AI generation correctly remains blocked.

## Development

The backend supports SQLite for quick local development: set `DATABASE_URL=sqlite:///./jobtailor.db`, then run `uvicorn app.main:app --reload` from `backend`. Run backend tests with `pytest`. The web app is a static React/TypeScript UI; Docker provides the simplest local run.

This release uses a deterministic keyword/evidence analyzer so it runs without sending personal data to an LLM. The agent interfaces and typed models are intentionally isolated for a future configured provider.
