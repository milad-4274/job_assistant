# Architecture

## Containers

```mermaid
flowchart LR
    subgraph Browser
        UI["React / TypeScript SPA\n(web/src)"]
    end

    subgraph Docker Compose
        API["FastAPI backend\n(backend/app)\n+ lualatex toolchain"]
        PG[(PostgreSQL 16\ncandidate_profiles, applications,\napprovals, artifacts)]
        RD[(Redis\nreserved for a future\nasync worker)]
        FS[["/data/artifacts\nrendered .tex + .pdf per application"]]
        CV[["/cv (read-only mount)\ncandidate's real LaTeX résumé"]]
        CL[["/cover_letter (read-only mount)\ncandidate's real LaTeX cover letter"]]
    end

    OpenAI[["OpenAI API\nStructured Outputs"]]

    UI -- "REST /api/v1/*" --> API
    API --> PG
    API -.reserved, unused today.-> RD
    API -- "reads templates" --> CV
    API -- "reads templates" --> CL
    API -- "writes tailored copies + compiled PDFs" --> FS
    API -- "analysis() / cover_letter()" --> OpenAI
```

Everything runs from `docker-compose.yml`: `postgres`, `redis`, `backend`
(built `FROM texlive/texlive:latest` so `lualatex` is available without a
separate rendering service), and `web` (static Vite build served by nginx).
Redis is provisioned for a future asynchronous worker; the current workflow is
fully synchronous, which keeps the approval guarantees easy to verify — a
request either returns a finished state transition or an error, never a
partial one.

## Backend module map

```mermaid
flowchart TD
    main["main.py\nFastAPI routes"] --> services["services.py\nanalyze(), cover_brief()"]
    main --> cv_template["cv_template.py\nparse / tailor / render the résumé"]
    main --> cover_letter_template["cover_letter_template.py\nrender the cover letter"]
    main --> rendering["rendering.py\ncompile_lualatex()"]
    main --> guards["guards.py\nvalidate_changes() (advisory)"]
    services --> cv_template
    services --> ai["ai.py\nTailoringAI (OpenAI Structured Outputs)"]
    services --> guards
    cv_template --> guards
    cover_letter_template --> guards
    main --> models["models.py\nSQLAlchemy ORM"]
    main --> domain["domain.py\nPydantic request/response + AI schemas"]
```

- **`domain.py`** — every request/response shape (`ProfileCreate`, `Proposal`,
  `Change`, `ExperienceDecision`, ...) plus the schemas hint the model with the
  OpenAI SDK's Structured Outputs (`AIAnalysis`, `AIChange`,
  `AIExperienceDecision`, `AICoverLetter`). Keeping the AI-facing schemas
  separate from the API-facing ones means a prompt/schema change can't
  silently change the public API contract.
- **`cv_template.py`** — parses the real `cv/*.tex` files into a structured
  `TemplateResume` (see [templates.md](templates.md)), builds the evidence
  ledger, folds an approved `Proposal` back into tailored content, and
  re-renders a compilable `cv/` copy per application.
- **`cover_letter_template.py`** — parses the candidate's fixed contact
  details out of `cover_letter/information.tex` and re-renders that one file
  with the tailored letter body; every other template file (fonts, class,
  layout) is copied through untouched.
- **`services.py`** — orchestrates one `analyze()` call: builds the evidence
  ledger, calls `TailoringAI`, falls back to a deterministic keyword matcher
  if `OPENAI_API_KEY` is unset or the call fails, scores the match, and runs
  `guards.validate_changes()` to attach (non-blocking) warnings.
- **`guards.py`** — independent, deterministic re-validation: every change
  must cite evidence IDs that exist in the ledger, skill additions must be
  individually traceable to the source text, and a summary rewrite is
  flagged past a 40%-changed-words threshold. Violations are attached to the
  proposal as advisory text; they are **never** used to reject an approval —
  see [workflow.md](workflow.md#guards-are-advisory-not-blocking).
- **`rendering.py`** — a single `compile_lualatex(directory, main_file)` call
  ing out to the `lualatex` binary baked into the backend image.
- **`ai.py`** — the only module that talks to OpenAI. Both calls
  (`analysis()`, `cover_letter()`) use `responses.parse()` with a Pydantic
  `text_format`, so the model's output is already schema-validated JSON, not
  free text to be re-parsed.

## Data model

```mermaid
erDiagram
    PROFILE ||--o{ APPLICATION : "has many"
    APPLICATION ||--o{ APPROVAL : "records"
    APPLICATION ||--o{ ARTIFACT : "produces"

    PROFILE {
        int id PK
        string name
        text resume_text "immutable SUMMARY/SKILLS/EXPERIENCE snapshot"
        datetime created_at
    }
    APPLICATION {
        int id PK
        int profile_id FK
        text job_description
        string company
        string role
        string source_url
        text notes "candidate-supplied evidence, editable pre-approval"
        string status "DRAFT | AWAITING_RESUME_APPROVAL | AWAITING_COVER_BRIEF_APPROVAL | READY | NEEDS_REVIEW"
        json analysis "MatchReport"
        json proposal "Proposal (changes + experience_order)"
        json cover_brief "tone/approach/key_messages/cautions"
        datetime created_at
    }
    APPROVAL {
        int id PK
        int application_id FK
        string kind "resume | cover_brief"
        json decision "what was approved, incl. overridden_warnings"
        datetime created_at
    }
    ARTIFACT {
        int id PK
        int application_id FK
        string kind "resume_tex | resume_pdf | cover_letter_tex | cover_letter_pdf"
        string path
        string checksum "sha256, recorded for audit"
        datetime created_at
    }
```

A `Profile.resume_text` is never mutated in place — each application snapshots
it at analysis time via `cv_template.parse_comprehensive()`. `Approval` rows
are an append-only audit trail: they record exactly which change IDs a human
selected and which guard warnings they knowingly overrode. `Artifact.checksum`
lets you verify a downloaded PDF matches what was actually compiled.

## Why local-first

No resume or job-description text is persisted anywhere outside the local
Postgres volume and the local `data/artifacts` folder. The only outbound call
is to the OpenAI API when a key is configured, and only the minimal ledger
text needed for that one analysis/letter call is sent — never the raw LaTeX
files or unrelated application data.
