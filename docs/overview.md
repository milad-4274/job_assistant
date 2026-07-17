# Job Application Tailor — Documentation

Local-first resume and cover-letter tailoring. Every proposed change is tied to
evidence from the candidate's own resume, nothing is written to a PDF without an
explicit human approval, and both the resume and cover letter render through the
candidate's real personal LaTeX templates.

This folder is the source of truth for how the system works. Start with whichever
page matches what you need:

| Page | Read this when you want to... |
|---|---|
| [architecture.md](architecture.md) | Understand the moving parts: services, data model, containers |
| [workflow.md](workflow.md) | Follow a single application end-to-end, with diagrams of every state and API call |
| [templates.md](templates.md) | Understand how the `cv/` and `cover_letter/` LaTeX folders are parsed, tailored, and re-rendered |
| [api.md](api.md) | Look up a specific endpoint's request/response shape |
| [usage-guide.md](usage-guide.md) | Get the most out of the app as a candidate: writing the resume, using notes, handling warnings |
| [development.md](development.md) | Run the stack, run tests, add a template, extend the domain model |

## The one-paragraph version

The candidate's resume lives as plain "SUMMARY / SKILLS / EXPERIENCE" text, seeded
from their real `cv/*.tex` files but editable to include *more* than what's
currently in the CV. For each job description, an LLM (OpenAI Structured Outputs)
proposes a **match report** (score + evidence-classified requirements) and a
**proposal** (summary/skill/bullet changes, plus which experience entries to
include and in what order) — every claim cites an evidence ID pulled straight from
the candidate's own text. A deterministic guard layer independently re-checks each
proposed change, but flags rather than blocks: the human's explicit selection
always wins. Once the candidate approves, the tailored content is spliced into a
copy of their real `cv/` LaTeX template and compiled with `lualatex`. The same
happens for the cover letter against the `cover_letter/` template, after the
candidate reviews and can edit an AI-drafted tone/approach brief. Nothing renders
until both approvals happen.
