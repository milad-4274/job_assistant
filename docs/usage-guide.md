# Usage guide

Practical advice for getting good tailoring output out of the app, beyond
just "click through the steps."

## 1. Make the intake text more comprehensive than your actual CV

The résumé textarea is pre-filled from your real `cv/` template via
`GET /cv-template/seed`, but it doesn't have to stay a mirror of it. The
tailoring step can only **select from and rearrange** what's in this text —
it can't invent an experience entry that isn't there. If you've held roles or
done work that isn't currently curated into your LaTeX CV (because it wasn't
relevant to every application), add it here as another `### title | company |
location | start - end` block with bullets. For a job where that experience
*is* relevant, the AI can now surface it near the top; for one where it
isn't, it can leave it out — but only if it exists in the text to begin with.
The same applies to individual bullets: a bullet you'd only want to show for
specific roles can be added under its experience entry even if it isn't in
the compiled CV today.

## 2. Use notes for anything not written down anywhere

The "Add notes for missed experience" box on the review screen exists
specifically for the case where a requirement in the job description is true
of you, but isn't reflected in any bullet or skill line yet — e.g. "I used
Kubernetes on the Acme Corp project, it's just not written up as a bullet."
Typing it there and re-analyzing turns it into citable evidence (`N1`, `N2`,
...) the AI can reference directly, either to upgrade a requirement's
classification or to draft a brand-new bullet under the right experience
entry. This is the intended way to close a "not proven" gap — editing the
proposed changes' evidence directly is not exposed, notes are the mechanism.

## 3. Read the score's gaps, not just the number

`analysis.formula` explains exactly how the percentage is computed (weighted
evidence coverage: must-have 60%, responsibility 25%, preferred 10%,
terminology 5%), and `analysis.gaps` lists every requirement that didn't get
evidence-backed. A modest score with a short, addressable gap list (via
notes) is more actionable than chasing a higher number by approving
questionable changes.

## 4. Warnings are advice, not a wall

Any proposed change flagged by the guard layer — an unclear evidence
citation, a skill string the guard couldn't find verbatim in your source
text, or a summary rewrite past ~40% changed words — starts **unchecked** and
shows a `⚠` explanation. You can still check it. Your explicit selection is
always honored; the app only refuses to render things you never selected in
the first place. Use the warning as a prompt to double check the claim is
actually true, not as a blocker to work around.

## 5. Curate the experience list deliberately

On the review screen, every experience entry has a checkbox (include/exclude)
and reorder arrows. The AI proposes an ordering via `experience_order`, but
this is exactly the kind of judgment call worth reviewing by hand — put your
most relevant role first even if the AI ranked it second, or drop an entry
entirely if it would dilute the résumé's focus for this specific job.

## 6. Steer the cover letter with tone and approach

The brief screen's `tone` and `approach` fields are pre-filled from a
deterministic brief (`services.cover_brief()`), but both are plain editable
text fields — this is the app's mechanism for "I want a different tone or a
different angle." Examples that work well:

- Tone: `"warm and enthusiastic, first person"`, `"formal and concise"`,
  `"confident but not boastful"`.
- Approach: `"Lead with the OCR/document-AI leadership experience since it
  matches this role most directly."`, `"Open with the migration project,
  keep it to three short paragraphs."`

The AI drafts only the body paragraphs — the letter's salutation and
signature always come from your `cover_letter/` template, so tone/approach
changes affect substance and voice, not the surrounding structure.

## 7. Everything is reviewable before you rely on it

Every render produces both a `.tex` artifact and a `.pdf` artifact
(`GET /applications/{id}/artifacts`). If a rendered PDF looks off, the `.tex`
source is the fastest way to see exactly what was substituted into your
template.

## 8. Nothing is final until you approve it, but approvals are one-way per stage

There's no "undo" on `resume-approval` or an approved `cover-brief-approval`
within the same application — review the checkboxes, notes, and experience
ordering before clicking approve. If you want a different set of tradeoffs
after seeing the rendered PDF, start a new application for the same job
description; each application is an independent, immutable audit trail.
