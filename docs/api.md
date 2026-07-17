# API reference

Base path: `/api/v1`. Interactive Swagger UI is always available at
`http://localhost:8000/docs`; this page is a narrative companion, not a
replacement for it.

## Health

`GET /health` → `{"status": "ok"}`

## Templates

### `GET /cv-template/seed`
Returns the candidate's real `cv/` template parsed into the plain-text
intake convention. Used to prefill the résumé textarea.

**Response** `{"text": "SUMMARY:\n...\n\nSKILLS:\n...\n\nEXPERIENCE:\n..."}`

## Profiles

### `POST /profiles` → `201`
An immutable snapshot of the candidate's comprehensive résumé text.

**Body** `{"name": str, "resume_text": str (min 20 chars)}`
**Response** `{"id": int, "name": str}`

## Applications

### `POST /applications` → `201`
Creates an application and runs `analyze()` synchronously — the response
already reflects a completed match report and proposal.

**Body**
```json
{
  "profile_id": 1,
  "job_description": "... (min 20 chars)",
  "company": "optional",
  "role": "optional",
  "source_url": "optional",
  "notes": "optional, max 4000 chars"
}
```
**Response** `{"id": int, "status": "AWAITING_RESUME_APPROVAL"}`

### `POST /applications/{id}/reanalyze`
Re-runs `analyze()` with updated notes. Only allowed while
`status == AWAITING_RESUME_APPROVAL`; returns `409` otherwise.

**Body** `{"notes": str (max 4000 chars)}`
**Response** `{"status": str, "analysis": MatchReport, "proposal": Proposal}`

### `GET /applications/{id}`
`{"id": int, "status": str, "company": str|null, "role": str|null}`

### `GET /applications/{id}/resume-structure`
The current `TemplateResume` for this application's profile, as parsed by
`parse_comprehensive()` — `{"summary": str, "skills": [...], "experiences": [...]}`.
Used to render the review screen's summary/skills/experience sections and to
resolve `experience_order` entries to their title/company/bullets.

### `GET /applications/{id}/analysis`
Returns the stored `MatchReport`:
```json
{
  "score": 78,
  "requirements": [
    {"text": "5+ years Python", "classification": "supported", "evidence_ids": ["K3", "X2B1"], "weight": 0.6}
  ],
  "strengths": ["..."],
  "gaps": ["..."],
  "formula": "Weighted evidence coverage: must-have 60%, responsibilities 25%, preferred 10%, terminology 5%.",
  "source": "openai" | "local fallback (OPENAI_API_KEY not configured or AI unavailable)"
}
```

### `GET /applications/{id}/proposal`
Returns the stored `Proposal`:
```json
{
  "summary_change_percent": 0,
  "changes": [
    {"id": "C1", "kind": "summary"|"skill"|"bullet", "before": "...", "after": "...", "evidence_ids": ["SUM"], "category": null, "selected": true}
  ],
  "experience_order": [{"experience_id": "X1", "include": true, "order": 0}],
  "compliant": true,
  "violations": ["C4: skill is not in source inventory"]
}
```
`violations` is advisory (see [workflow.md](workflow.md#guards-are-advisory-not-blocking)) — the frontend uses it only to default the matching change's `selected` to `false` and to render an inline warning; it is never used to block `resume-approval`.

### `POST /applications/{id}/resume-approval`
Only allowed while `status == AWAITING_RESUME_APPROVAL` (`409` otherwise);
`422` if `approved_change_ids` contains an id not present in the stored
proposal. Renders and compiles the tailored résumé PDF synchronously.

**Body**
```json
{
  "approved_change_ids": ["C1", "C3"],
  "experience_order": [{"experience_id": "X1", "include": true, "order": 0}],
  "comment": "optional"
}
```
**Response** `{"status": "AWAITING_COVER_BRIEF_APPROVAL", "cover_brief": {...}}`, or `500` (status becomes `NEEDS_REVIEW`) if `lualatex` fails.

### `GET /applications/{id}/cover-brief`
Returns the stored brief: `{"tone": str, "approach": str, "key_messages": [str], "cautions": [str], "suggestions": [str]}`.

### `POST /applications/{id}/cover-brief-approval`
Only allowed while `status == AWAITING_COVER_BRIEF_APPROVAL` (`409`
otherwise). `tone`/`comment` override the corresponding brief fields before
the AI drafts the letter — this is the app's cover-letter steering control
(different tone, different angle/approach).

**Body** `{"approved": bool, "tone": "optional override", "comment": "optional override, used as 'approach'"}`

- `approved: false` → records the decision, brief stays pending, no letter is
  drafted. **Response** `{"status": "AWAITING_COVER_BRIEF_APPROVAL", "message": "Brief remains pending"}`
- `approved: true` → drafts the letter via `TailoringAI.cover_letter()`,
  rejects it (`422`, status becomes `NEEDS_REVIEW`) if any paragraph is
  uncited or cites an id outside the evidence ledger, otherwise renders and
  compiles the PDF. **Response** `{"status": "READY"}`, or `500`
  (`NEEDS_REVIEW`) if `lualatex` fails.

## Artifacts

### `GET /applications/{id}/artifacts`
`[{"id": int, "kind": "resume_tex"|"resume_pdf"|"cover_letter_tex"|"cover_letter_pdf", "path": str, "checksum": "sha256 hex"}]`

### `GET /artifacts/{id}/download`
Streams the file (`application/pdf` or `application/x-tex` by extension).
`404` if the artifact row or the file on disk is missing.
