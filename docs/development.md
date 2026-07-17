# Development

## Full stack (Docker)

```bash
docker compose up --build
```

- Web UI: http://localhost:5173
- API + Swagger docs: http://localhost:8000/docs
- Postgres and Redis run as their own services; artifacts persist in
  `./data/artifacts` on the host via a bind mount.

Rebuild a single service after a code change: `docker compose up -d --build backend`
(or `web`). The backend image is `FROM texlive/texlive:latest` so `lualatex`
and the full TeX Live toolchain are available inside the container — no host
LaTeX install is required, and none of the resume/cover-letter rendering
tests are meaningful outside Docker.

On Windows with Git Bash, prefix any `docker compose exec` call that passes a
Unix absolute path with `MSYS_NO_PATHCONV=1` (e.g.
`MSYS_NO_PATHCONV=1 docker compose exec backend ls /cv`), otherwise Git Bash
rewrites the path as if it were a Windows path.

## Backend only

Requires Python 3.11+.

```bash
cd backend
pip install -e .
DATABASE_URL=sqlite:///./jobtailor.db uvicorn app.main:app --reload
```

SQLite is fine for quick local iteration on non-rendering logic, but
`lualatex` still won't be present outside the Docker image, so
`resume-approval` / `cover-brief-approval` will fail locally unless TeX Live
is installed on the host.

Run tests:

```bash
cd backend
pytest
```

`backend/pyproject.toml` pins `pythonpath = ["."]` and `testpaths = ["tests"]`
so `pytest` from `backend/` picks up `app` without extra configuration.

`Base.metadata.create_all(engine)` runs on startup as a local-development
bootstrap — there is no migration tool wired in yet. Add Alembic before
shipping any schema change beyond local experimentation.

## Frontend only

```bash
cd web
npm install
npm run dev
```

`npm run dev` runs Vite against `http://localhost:8000` for the API — either
run the backend via Docker alongside it, or point `web/vite.config` /
requests at wherever the backend is running. `npm run build` runs `tsc` (type
check) then `vite build`; the backend has no equivalent local type-check step
beyond `pytest`.

## Configuration

All settings are read from `backend/app/core.py`'s `Settings`
(`pydantic-settings`, sourced from `.env`):

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./jobtailor.db` | Overridden to Postgres in `.env` for Docker |
| `ARTIFACT_ROOT` | `/data/artifacts` | Where rendered `.tex`/`.pdf` files are written |
| `CV_TEMPLATE_ROOT` | *(not env-configurable; hardcoded `/cv`)* | Mount point for the résumé LaTeX template |
| `COVER_LETTER_TEMPLATE_ROOT` | *(hardcoded `/cover_letter`)* | Mount point for the cover-letter LaTeX template |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed origins |
| `OPENAI_API_KEY` | unset | Enables AI analysis/drafting; without it, `analyze()` falls back to a deterministic keyword matcher and cover-letter generation is blocked |
| `OPENAI_MODEL` | `gpt-5.6` | Model passed to `responses.parse()` |

`.env` is prefilled with safe local Docker defaults; copy `.env.example` over
it to reset. Never commit a real `OPENAI_API_KEY`.

## Swapping in a different personal LaTeX template

See [templates.md](templates.md#adding-or-swapping-a-template) — the parsers
in `cv_template.py` and `cover_letter_template.py` are coupled to specific
macro names from the current `cv/` and `cover_letter/` templates. Point
`docker-compose.yml`'s `./cv:/cv:ro` / `./cover_letter:/cover_letter:ro`
mounts at a different folder and adjust the regexes to match its macros.

## Extending the domain model

`backend/app/domain.py` has two families of Pydantic models that are easy to
conflate but serve different purposes:

- **API models** (`ProfileCreate`, `Proposal`, `Change`, `ResumeApproval`,
  ...) define the FastAPI request/response contract.
- **AI models** (`AIAnalysis`, `AIChange`, `AIExperienceDecision`,
  `AICoverLetter`) are passed as `text_format=` to
  `client.responses.parse()` and define exactly what OpenAI's Structured
  Outputs is constrained to return.

Keep them separate: changing an AI model changes what you're asking the model
to produce (and may need a matching prompt change in `ai.py`), while changing
an API model changes what the frontend receives. `services.analyze()` is the
translation layer between the two — it maps `AIChange` → `Change`,
`AIRequirement` → `Requirement`, filtering/clamping as it goes (e.g. dropping
evidence ids that don't actually exist in the ledger before they ever reach
`Change.evidence_ids`).

## Tests

`backend/tests/test_guards.py` covers the deterministic guard logic
(`summary_change_percent`, `escape_latex`, per-skill source-inventory
checking). There is no test suite for the AI-integration paths or LaTeX
rendering today — those are best verified by an end-to-end run through Docker
(create a profile/application, approve both stages, inspect the resulting
PDFs) since they depend on `lualatex` and, optionally, a live OpenAI call.
