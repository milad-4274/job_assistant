# Job Application Tailor

Local-first resume and cover-letter tailoring with evidence links, deterministic policy guards, and explicit approval gates. Résumés and cover letters render through your own personal LaTeX templates (`cv/`, `cover_letter/`) via `lualatex`.

Full documentation, including architecture and workflow diagrams, lives in **[docs/overview.md](docs/overview.md)**.

## Quick start

1. Review `.env` (it is prefilled with safe local Docker defaults); copy `.env.example` over it if you need to reset it.
2. Start Docker Desktop, then run `docker compose up --build`.
3. Open http://localhost:5173. The API docs are at http://localhost:8000/docs.

The initial profile is pasted into the app (pre-filled from `cv/`) and stored as an immutable version. Paste a job description, inspect its explainable match report, approve selected resume changes, then approve the cover brief. PDFs are rendered only after these gates. Artifacts persist in `data/artifacts`.

## Enable OpenAI tailoring

1. Create an API key in the [OpenAI API dashboard](https://platform.openai.com/api-keys).
2. Set `OPENAI_API_KEY=...` in the local `.env` file. Do not put this key in `web/`, source code, or a committed file.
3. Restart the backend: `docker compose up -d --build backend`.

With the key present, the backend uses OpenAI Structured Outputs for job analysis, resume proposals, and the cover letter. Without it, matching falls back to a deterministic keyword matcher, and cover-letter generation is blocked.

## Development

See [docs/development.md](docs/development.md) for backend-only/frontend-only setup, configuration variables, and how to swap in a different personal LaTeX template.
