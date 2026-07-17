# LaTeX templates

The app never generates a résumé or cover letter from a generic built-in
template. It renders the candidate's own personal LaTeX projects — `cv/`
(a `yaac-another-awesome-cv`-based résumé) and `cover_letter/` (a
Ubuntu-font, `fontspec`-based cover letter) — and only regenerates the small
number of files that hold dynamic content. Fonts, class files, icons, the
photo, and all layout stay byte-identical to the source template.

Both folders are mounted **read-only** into the backend container
(`docker-compose.yml`: `./cv:/cv:ro`, `./cover_letter:/cover_letter:ro`).
Every render starts by `shutil.copytree`-ing the template into
`data/artifacts/{application_id}/{cv|cover_letter}/`, then overwriting just
the dynamic file(s) in that copy before invoking `lualatex`. The originals are
never touched.

## Résumé (`cv/`, `backend/app/cv_template.py`)

### Parsing

`load_template()` reads three of the template's `\input`-ed section files and
extracts structured data with targeted regexes (after
`strip_latex_comments()` removes anything after an unescaped `%`, so a
disabled `% \item ...` line can never leak into parsed output):

| Source file | Parsed into | How |
|---|---|---|
| `section_headline.tex` | `TemplateResume.summary` | Content of the `minipage` block |
| `section_competences.tex` | `TemplateResume.skills` (`[{category, items}]`) | Each `\keywordsentry{category}{comma list}` |
| `section_experience_short.tex` | `TemplateResume.experiences` (`[{id, title, company, location, start, end, bullets}]`) | Each `\experience{...}{...}{...}{...}{...}{...}{...}` (7 brace groups, read with nesting-aware `_read_groups`), bullets from `\item` inside its `itemize` |

`delatex()` turns each captured fragment into plain text for
display/evidence-matching (`\textbf{X}` → `X`, `\%` → `%`, `$\rightarrow$` →
`→`, ...); `to_latex()` is its inverse for freshly authored text going back
into the template, so escaping is symmetric and a round-tripped-unedited
bullet renders identically to the original.

Every experience entry and bullet gets a **stable id**: `X1`, `X2`, ... per
entry in document order, `X1B1`, `X1B2`, ... per bullet within an entry. These
ids are what the AI cites as evidence and what the frontend uses to target
edits — they are recomputed the same way on every parse, so they stay stable
as long as the source template's entry order doesn't change.

### The comprehensive intake text

`GET /api/v1/cv-template/seed` returns `seed_text()` — the parsed template
rendered back out as a plain-text convention:

```
SUMMARY:
<summary>

SKILLS:
<category>: <item>, <item>, ...

EXPERIENCE:
### <title> | <company> | <location> | <start> - <end>
- <bullet>
- <bullet>
```

This seeds the intake textarea, but the candidate can extend it freely —
add an `EXPERIENCE:` block for a role that exists in their career but isn't
currently curated into the LaTeX CV, or add bullets to an existing block. This
is the mechanism behind the app's core résumé-tailoring capability: **the
candidate's real CV is a curated subset of their full history, and the
tailoring step chooses which subset to surface for a given job.**
`parse_comprehensive()` parses this same convention back into a
`TemplateResume` — structurally identical to `load_template()`'s output, just
sourced from candidate-editable text instead of the read-only template files.

### Evidence ledger

`evidence_ledger(resume, notes)` flattens a `TemplateResume` into
`{id: text}`: `SUM` for the summary, `K1, K2, ...` for every skill item across
every category, `X{n}B{m}` for every bullet, and `N1, N2, ...` for every
non-empty line of candidate notes. This dict is exactly what's sent to the AI
and exactly what `guards.validate_changes()` checks citations against — there
is one evidence vocabulary shared by the prompt, the guard, and the frontend's
warning display.

### Tailoring and rendering

`apply_tailoring(resume, changes, experience_order)` folds an approved
`Proposal` back into concrete content:

- `kind="summary"` replaces `resume.summary` outright.
- `kind="skill"` appends `change.after` to the named category (creating it if
  new).
- `kind="bullet"` either overrides an existing bullet's text (if `change.id`
  matches a real `X{n}B{m}`) or appends a brand-new bullet under
  `change.category`'s experience id.
- `experience_order` (a list of `{experience_id, include, order}`) decides
  which experience entries survive and in what order; entries the AI didn't
  mention keep their original position, appended after the ones it did.

`render_cv()` copies the template, then overwrites exactly three files with
freshly rendered LaTeX built from the tailored data:
`section_headline.tex`, `section_competences.tex`,
`section_experience_short.tex`. `compile_lualatex()` then runs
`lualatex -interaction=nonstopmode -halt-on-error cv.tex` in that directory.

## Cover letter (`cover_letter/`, `backend/app/cover_letter_template.py`)

The cover letter template is simpler: the candidate's fixed identity fields
(`name`, `email`, `phone`, `website`, `github`, `linkedin`) already live in
`information.tex` as `\newcommand*\name{...}`-style macros and never change.
`parse_identity()` reads them back out (skipping commented lines) so they can
be re-emitted verbatim.

`render_information()` writes a fresh `information.tex` containing: the
identity macros, `\empty`-sentinel recipient fields (the template's own
"Hiring Manager" fallback triggers off `\ifthenelse{\NOT\equal{...}{\empty}}`,
so leaving these as `\empty` is intentional, not a placeholder bug), the
company name pulled from `Application.company`, `\empty`-sentinel company
address fields, and finally `\letter{...}` containing the AI-drafted body
paragraphs (LaTeX-escaped, joined with blank lines).

`render_letter()` copies the template folder and overwrites only
`information.tex`; `main.tex`, `commands.tex`, `configuration.tex`, and the
bundled Ubuntu fonts pass through untouched. Compilation is
`lualatex -interaction=nonstopmode -halt-on-error main.tex`.

The AI is explicitly instructed (`ai.py`'s `cover_letter()` system prompt) to
write **body paragraphs only** — no salutation, no closing, no signature —
because the template supplies "Dear Hiring Manager," and the signature block
itself. This split exists to avoid a real bug that was caught during
development: the AI's own salutation/closing duplicating the template's,
producing two "Dear ..." lines and two sign-offs in the rendered PDF.

## Adding or swapping a template

Both parsers are coupled to their template's specific macro names
(`\experience`, `\keywordsentry`, `\newcommand*\name{...}`, ...). To point the
app at a different personal LaTeX résumé or cover letter, either adapt the
source `.tex` files to match the macros these parsers expect, or adjust the
regexes in `cv_template.py` / `cover_letter_template.py` to match the new
template's macros — the ids, evidence ledger, and rendering flow around them
don't need to change.
