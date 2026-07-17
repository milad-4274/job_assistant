# Workflow

## Application status state machine

```mermaid
stateDiagram-v2
    [*] --> AWAITING_RESUME_APPROVAL: POST /applications\n(analyze() runs immediately)
    AWAITING_RESUME_APPROVAL --> AWAITING_RESUME_APPROVAL: POST /applications/{id}/reanalyze\n(notes added, proposal refreshed)
    AWAITING_RESUME_APPROVAL --> AWAITING_COVER_BRIEF_APPROVAL: POST /resume-approval\n(résumé PDF compiled)
    AWAITING_RESUME_APPROVAL --> NEEDS_REVIEW: lualatex compile failed
    AWAITING_COVER_BRIEF_APPROVAL --> READY: POST /cover-brief-approval\n{approved:true}\n(letter PDF compiled)
    AWAITING_COVER_BRIEF_APPROVAL --> AWAITING_COVER_BRIEF_APPROVAL: POST /cover-brief-approval\n{approved:false}\n(brief stays pending)
    AWAITING_COVER_BRIEF_APPROVAL --> NEEDS_REVIEW: AI letter uncited/invalid,\nor lualatex compile failed
    READY --> [*]
    NEEDS_REVIEW --> [*]
```

An application is created *already analyzed* — there's no separate "run
analysis" step the candidate waits on beyond the initial request. `DRAFT` in
`Status` is reserved for a future async path; the synchronous flow goes
straight to `AWAITING_RESUME_APPROVAL`. `NEEDS_REVIEW` is a dead end today: it
marks that rendering failed after an approval was already recorded, so the
audit trail stays honest instead of silently retrying.

## End-to-end sequence

```mermaid
sequenceDiagram
    actor C as Candidate
    participant UI as React SPA
    participant API as FastAPI
    participant AI as OpenAI (TailoringAI)
    participant TeX as lualatex

    C->>UI: Open app
    UI->>API: GET /cv-template/seed
    API-->>UI: SUMMARY/SKILLS/EXPERIENCE text parsed from cv/*.tex
    C->>UI: Edit résumé text, paste job description, optional notes
    UI->>API: POST /profiles (name, resume_text)
    UI->>API: POST /applications (profile_id, job_description, notes)
    API->>API: parse_comprehensive() -> TemplateResume
    API->>API: evidence_ledger() (SUM/K.../X.B.../N... ids)
    API->>AI: analysis(resume, job_description, ledger, notes)
    AI-->>API: requirements + changes + experience_order (evidence-cited)
    API->>API: guards.validate_changes() -> advisory violations
    API-->>UI: {id, status: AWAITING_RESUME_APPROVAL}
    UI->>API: GET analysis, GET proposal, GET resume-structure
    API-->>UI: MatchReport, Proposal (warnings unselected by default), TemplateResume

    opt Candidate adds missed context
        C->>UI: Type a note ("I used Kubernetes on the Acme project")
        UI->>API: POST /applications/{id}/reanalyze {notes}
        API->>AI: analysis() again, note now an N-id in the ledger
        API-->>UI: refreshed analysis + proposal
    end

    C->>UI: Check/uncheck changes, include/exclude/reorder experience entries
    C->>UI: Approve selected resume changes
    UI->>API: POST /resume-approval {approved_change_ids, experience_order}
    API->>API: validate_changes() again (advisory only, logged as overridden_warnings)
    API->>API: apply_tailoring() -> summary, skill categories, ordered experience entries
    API->>API: render_cv() -> tailored copy of cv/
    API->>TeX: lualatex cv.tex
    TeX-->>API: cv.pdf
    API-->>UI: {status: AWAITING_COVER_BRIEF_APPROVAL, cover_brief}

    C->>UI: Edit tone / approach, approve brief
    UI->>API: POST /cover-brief-approval {approved:true, tone, comment}
    API->>AI: cover_letter(name, job_description, brief, ledger)
    AI-->>API: paragraphs + paragraph_evidence (must fully cite the ledger)
    API->>API: render_letter() -> tailored copy of cover_letter/
    API->>TeX: lualatex main.tex
    TeX-->>API: cover-letter.pdf
    API-->>UI: {status: READY}
    UI->>API: GET /applications/{id}/artifacts
    C->>UI: Download résumé + cover letter PDFs (and their .tex sources)
```

## Guards are advisory, not blocking

This is a deliberate policy, not an oversight: **an explicit human selection
always wins.** `guards.validate_changes()` runs at proposal time (to decide
which checkboxes start *unselected*) and again at approval time (to record
which warnings the candidate knowingly overrode) — but a guard violation never
raises an HTTP error or disables the approve action. Concretely:

- Every proposed change ships with `selected: false` if it triggers a
  violation (missing evidence citation, an added skill not traceable to the
  source text, or a summary rewrite past the 40%-changed-words threshold);
  everything else defaults to `selected: true`.
- The UI shows the violation text inline (`⚠ ...`) next to any change the
  candidate checks anyway, and a one-line reminder above the approve button
  ("N selected item(s) are flagged... your selection is final").
- `resume-approval` re-runs the same check on the final selected set purely
  to persist `overridden_warnings` on the `Approval` row — for audit, never
  for gating.

This exists because the candidate is the ultimate source of truth about their
own experience: if a guard's heuristic (e.g. "does this skill string appear
verbatim in the source text") is wrong for a specific case, the candidate
should never be blocked from asserting a fact about their own history.

## Notes: turning missed context into evidence

The "Add notes for missed experience" box on the review screen exists because
the evidence ledger only contains what's already text — summary, skills,
and existing bullets. If the candidate has real, relevant experience that
isn't reflected anywhere in `resume_text`, typing it as a note and clicking
**Re-analyze with notes**:

1. Persists the note on `Application.notes`.
2. Adds it to the evidence ledger as `N1`, `N2`, ... (one entry per non-empty
   line).
3. Re-runs `analyze()` so the AI can now cite `N`-ids directly, both as
   evidence for previously-unsupported requirements and as the backing fact
   for a brand-new bullet under the relevant experience entry.

Notes can only be edited before the résumé is approved
(`AWAITING_RESUME_APPROVAL`) — once tailoring is approved and rendered, the
evidence set for that application is locked, matching the same "nothing
changes without approval" guarantee that governs rendering.
