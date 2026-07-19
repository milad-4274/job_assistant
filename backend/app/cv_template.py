import re
import shutil
from pathlib import Path
from .core import settings
from .cover_letter_template import IDENTITY_FIELDS, parse_identity
from .guards import escape_latex

def _read_groups(text: str, start: int, count: int) -> tuple[list[str], int]:
    """Reads `count` brace-delimited {...} groups starting at or after `start`, honoring nested braces."""
    groups = []
    i = start
    for _ in range(count):
        while text[i] != "{":
            i += 1
        i += 1
        depth = 1
        content_start = i
        while depth > 0:
            if text[i] == "{": depth += 1
            elif text[i] == "}": depth -= 1
            i += 1
        groups.append(text[content_start:i - 1])
    return groups, i

def delatex(value: str) -> str:
    """Best-effort plain-text rendering of a template's LaTeX fragment, for display and evidence matching only."""
    value = value.replace("$\\rightarrow$", "→").replace("$\\approx$", "≈")
    value = re.sub(r"\\%", "%", value)
    value = re.sub(r"\\&", "&", value)
    value = re.sub(r"\\_", "_", value)
    value = re.sub(r"\\#", "#", value)
    value = re.sub(r"\\textbf\{([^{}]*)\}", r"\1", value)
    value = re.sub(r"\\textsc\{([^{}]*)\}", r"\1", value)
    value = re.sub(r"\\emph\{([^{}]*)\}", r"\1", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value

def to_latex(value: str) -> str:
    """Inverse of delatex for freshly authored plain text: escape, then restore the two symbols this template favors."""
    escaped = escape_latex(value)
    return escaped.replace("→", "$\\rightarrow$").replace("≈", "$\\approx$")

def strip_latex_comments(text: str) -> str:
    """Drops everything from an unescaped % to end of line, so commented-out source (e.g. a disabled \\item) never leaks into parsed content."""
    lines = []
    for line in text.split("\n"):
        i = 0
        while True:
            idx = line.find("%", i)
            if idx == -1:
                lines.append(line); break
            if idx > 0 and line[idx - 1] == "\\":
                i = idx + 1; continue
            lines.append(line[:idx]); break
    return "\n".join(lines)

def parse_headline(text: str) -> str:
    match = re.search(r"\\begin\{minipage\}\{\\textwidth\}(.*?)\\end\{minipage\}", text, re.S)
    return delatex(match.group(1)) if match else ""

def parse_competences(text: str) -> list[dict]:
    categories = []
    for match in re.finditer(r"\\keywordsentry\{([^{}]*)\}\{([^{}]*)\}", text):
        category = delatex(match.group(1))
        items = [delatex(item) for item in match.group(2).split(",") if item.strip()]
        categories.append({"category": category, "items": items})
    return categories

def parse_experience(text: str) -> list[dict]:
    entries = []
    n = 0
    pos = 0
    while True:
        idx = text.find("\\experience", pos)
        if idx == -1: break
        groups, end = _read_groups(text, idx, 7)
        n += 1
        start, title, company, location, finish, body, tags = groups
        bullets = []
        for m, item in enumerate(re.findall(r"\\item\s*(.*?)(?=\\item|\\end\{itemize\})", body, re.S), 1):
            bullet_text = delatex(item)
            if bullet_text: bullets.append({"id": f"X{n}B{m}", "text": bullet_text})
        entries.append({
            "id": f"X{n}", "start": start.strip(), "end": finish.strip(),
            "title": delatex(title), "company": delatex(company), "location": delatex(location),
            "bullets": bullets,
        })
        pos = end
    return entries

class TemplateResume:
    def __init__(self, summary: str, skills: list[dict], experiences: list[dict], identity: dict[str, str] | None = None):
        self.summary = summary
        self.skills = skills
        self.experiences = experiences
        self.identity = identity or {}

SECTION_LABELS = {
    "en": {"skills": "Technical Skills", "experience": "Work Experience"},
    "de": {"skills": "Fachkenntnisse", "experience": "Berufserfahrung"},
}

def _template_root(language: str) -> Path:
    return settings.cv_template_root_de if language == "de" else settings.cv_template_root

def load_template() -> TemplateResume:
    root = settings.cv_template_root
    headline = strip_latex_comments((root / "section_headline.tex").read_text(encoding="utf-8"))
    competences = strip_latex_comments((root / "section_competences.tex").read_text(encoding="utf-8"))
    experience = strip_latex_comments((root / "section_experience_short.tex").read_text(encoding="utf-8"))
    return TemplateResume(parse_headline(headline), parse_competences(competences), parse_experience(experience), parse_identity())

def seed_text(template: TemplateResume) -> str:
    lines = ["IDENTITY:"]
    for field in IDENTITY_FIELDS:
        lines.append(f"{field}: {template.identity.get(field, '')}")
    lines += ["", "SUMMARY:", template.summary, "", "SKILLS:"]
    for category in template.skills:
        lines.append(f"{category['category']}: {', '.join(category['items'])}")
    lines += ["", "EXPERIENCE:"]
    for entry in template.experiences:
        lines.append(f"### {entry['title']} | {entry['company']} | {entry['location']} | {entry['start']} - {entry['end']}")
        for bullet in entry["bullets"]:
            lines.append(f"- {bullet['text']}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"

def parse_identity_block(text: str) -> dict[str, str]:
    identity_match = re.search(r"IDENTITY:\s*(.*?)(?=\nSUMMARY:|\nSKILLS:|\nEXPERIENCE:|\Z)", text, re.S | re.I)
    identity: dict[str, str] = {}
    if identity_match:
        for line in identity_match.group(1).splitlines():
            line = line.strip()
            if not line or ":" not in line: continue
            field, value = line.split(":", 1)
            field = field.strip().lower()
            if field in IDENTITY_FIELDS and value.strip(): identity[field] = value.strip()
    return identity

def resolve_identity(resume: TemplateResume) -> tuple[dict[str, str], list[str]]:
    """Merges identity parsed from the candidate's resume text over the template's own contact defaults. Only name and email are required to proceed - anything still blank after that merge is reported so the caller can prompt for it."""
    defaults = parse_identity()
    identity = {field: (resume.identity.get(field) or defaults.get(field) or "") for field in IDENTITY_FIELDS}
    missing = [field for field in ("name", "email") if not identity[field]]
    return identity, missing

def parse_comprehensive(text: str) -> TemplateResume:
    """Parses the SUMMARY / SKILLS / EXPERIENCE convention the intake textarea is seeded with, extended by the candidate with any experience or bullets not already in the template."""
    identity = parse_identity_block(text)
    summary_match = re.search(r"SUMMARY:\s*(.*?)(?=\nSKILLS:|\nEXPERIENCE:|\Z)", text, re.S | re.I)
    skills_match = re.search(r"SKILLS:\s*(.*?)(?=\nEXPERIENCE:|\Z)", text, re.S | re.I)
    experience_match = re.search(r"EXPERIENCE:\s*(.*)", text, re.S | re.I)
    summary = summary_match.group(1).strip() if summary_match else ""
    skills = []
    if skills_match:
        for line in skills_match.group(1).splitlines():
            line = line.strip()
            if not line or ":" not in line: continue
            category, items = line.split(":", 1)
            skills.append({"category": category.strip(), "items": [i.strip() for i in items.split(",") if i.strip()]})
    experiences = []
    if experience_match:
        blocks = re.split(r"\n(?=###\s)", experience_match.group(1).strip())
        for n, block in enumerate(blocks, 1):
            block = block.strip()
            if not block.startswith("###"): continue
            header, *bullet_lines = block.splitlines()
            parts = [p.strip() for p in header[3:].split("|")]
            title, company, location = (parts + ["", "", ""])[:3]
            dates = parts[3] if len(parts) > 3 else ""
            start, _, end = dates.partition("-")
            bullets = []
            for m, line in enumerate((l.strip() for l in bullet_lines), 1):
                if line.startswith("-"):
                    bullet_text = line[1:].strip()
                    if bullet_text: bullets.append({"id": f"X{n}B{m}", "text": bullet_text})
            experiences.append({"id": f"X{n}", "start": start.strip(), "end": end.strip(), "title": title, "company": company, "location": location, "bullets": bullets})
    return TemplateResume(summary, skills, experiences, identity)

def evidence_ledger(resume: TemplateResume, notes: str = "") -> dict[str, str]:
    ledger: dict[str, str] = {}
    if resume.summary: ledger["SUM"] = resume.summary
    k = 0
    for category in resume.skills:
        for item in category["items"]:
            k += 1
            ledger[f"K{k}"] = item
    for entry in resume.experiences:
        for bullet in entry["bullets"]:
            ledger[bullet["id"]] = bullet["text"]
    ledger.update({f"N{n}": line.strip() for n, line in enumerate((notes or "").splitlines(), 1) if line.strip()})
    return ledger

def flatten_text(resume: TemplateResume, notes: str = "") -> str:
    parts = [resume.summary, notes]
    parts += [b["text"] for e in resume.experiences for b in e["bullets"]]
    parts += [item for c in resume.skills for item in c["items"]]
    return "\n".join(p for p in parts if p)

def describe_for_ai(resume: TemplateResume) -> str:
    lines = [f"SUMMARY [SUM]: {resume.summary}", "", "SKILLS:"]
    k = 0
    for category in resume.skills:
        entries = []
        for item in category["items"]:
            k += 1
            entries.append(f"{item} [K{k}]")
        lines.append(f"- {category['category']}: {', '.join(entries)}")
    lines += ["", "EXPERIENCE (candidate ids in brackets; use experience_order to choose which of these are included - order is decided by the app, not you):"]
    for entry in resume.experiences:
        lines.append(f"[{entry['id']}] {entry['title']} | {entry['company']} | {entry['location']} | {entry['start']} - {entry['end']}")
        for bullet in entry["bullets"]:
            lines.append(f"  - [{bullet['id']}] {bullet['text']}")
    return "\n".join(lines)

_MONTHS = {name.lower()[:3]: i + 1 for i, name in enumerate(["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"], start=1)}
_MONTHS.update({"mär": 3, "mrz": 3, "mai": 5, "okt": 10, "dez": 12})
_PRESENT_WORDS = {"present", "current", "currently", "now", "heute", "jetzt", "aktuell", "gegenwärtig", "gegenwartig"}

def _date_key(value: str) -> tuple[int, int]:
    """Sort key for reverse-chronological ordering: (year, month), treating an open-ended/"Present"-style end date
    as the most recent. Experience order is never a tailoring decision - it's always derived from this."""
    text = (value or "").strip().lower()
    if not text: return (0, 0)
    if any(word in text for word in _PRESENT_WORDS): return (9999, 12)
    match = re.search(r"([a-zäöüß]{3,})\D{0,3}(\d{4})", text)
    if match: return (int(match.group(2)), _MONTHS.get(match.group(1)[:3], 0))
    match = re.search(r"(\d{4})", text)
    if match: return (int(match.group(1)), 0)
    return (0, 0)

def sort_chronologically(entries: list[dict]) -> list[dict]:
    return sorted(entries, key=lambda e: _date_key(e["end"]), reverse=True)

def diff_marks(baseline: TemplateResume, summary: str, categories: list[dict], entries: list[dict]) -> dict:
    """Compares tailored content against the candidate's original resume text so the preview render can highlight
    exactly what changed - independent of how many tailoring/refinement rounds produced the final text."""
    base_categories = {c["category"]: set(c["items"]) for c in baseline.skills}
    base_bullets = {e["id"]: [b["text"] for b in e["bullets"]] for e in baseline.experiences}
    changed_skills = {
        (c["category"], item)
        for c in categories for item in c["items"]
        if item not in base_categories.get(c["category"], set())
    }
    changed_bullets = {
        (e["id"], i)
        for e in entries for i, text in enumerate(e["bullets"])
        if i >= len(base_bullets.get(e["id"], [])) or text != base_bullets[e["id"]][i]
    }
    return {"summary": summary != baseline.summary, "skills": changed_skills, "bullets": changed_bullets}

def apply_tailoring(resume: TemplateResume, changes: list, experience_order: list) -> tuple[str, list[dict], list[dict]]:
    """Folds approved changes into the parsed resume: summary swap, skill additions by category, and bullet edits/additions.
    Included experiences are always ordered reverse-chronologically - never by AI or user choice."""
    summary = resume.summary
    categories = [{"category": c["category"], "items": list(c["items"])} for c in resume.skills]
    category_index = {c["category"]: c for c in categories}
    existing_bullet_ids = {b["id"] for e in resume.experiences for b in e["bullets"]}
    bullet_overrides: dict[str, str] = {}
    new_bullets_by_experience: dict[str, list[str]] = {}
    for change in changes:
        # Applied first so a same-response "skill" addition can already target the renamed/translated category.
        if change.kind != "skill_category": continue
        target = category_index.get(change.before)
        if target is None: continue
        target["items"] = [item.strip() for item in change.after.split(",") if item.strip()]
        new_name = change.category or change.before
        if new_name != change.before:
            target["category"] = new_name
            del category_index[change.before]; category_index[new_name] = target
    for change in changes:
        if change.kind == "summary":
            summary = change.after
        elif change.kind == "skill":
            name = change.category or "Additional Skills for this Role"
            target = category_index.get(name)
            if target is None:
                target = {"category": name, "items": []}
                categories.append(target); category_index[name] = target
            if change.after not in target["items"]: target["items"].append(change.after)
        elif change.kind == "bullet":
            if change.id in existing_bullet_ids: bullet_overrides[change.id] = change.after
            elif change.category: new_bullets_by_experience.setdefault(change.category, []).append(change.after)
    decisions = {d.experience_id: d for d in experience_order}
    included_ids = [e["id"] for e in resume.experiences if e["id"] not in decisions or decisions[e["id"]].include]
    entries_by_id = {e["id"]: e for e in resume.experiences}
    final_entries = []
    for entry in sort_chronologically([entries_by_id[eid] for eid in included_ids]):
        bullets = [bullet_overrides.get(b["id"], b["text"]) for b in entry["bullets"]]
        bullets += new_bullets_by_experience.get(entry["id"], [])
        final_entries.append({**entry, "bullets": bullets})
    return summary, categories, final_entries

def _highlight(latex: str) -> str:
    # \colorbox can't wrap, so box each word separately (joined by normal breakable spaces)
    # instead of the whole span -- soul's \hl wraps but its box reconstruction fatally
    # errors on LuaLaTeX+fontspec ligatures/hyphenation, which German compounds hit constantly.
    return " ".join("\\colorbox{yellow}{" + word + "}" for word in latex.split())

def render_headline(summary: str, changed: bool = False) -> str:
    body = to_latex(summary)
    if changed: body = _highlight(body)
    return "\\begin{minipage}{\\textwidth}\n    " + body + "\n\\end{minipage}\n"

def render_competences(categories: list[dict], language: str = "en", changed_items: set[tuple[str, str]] | None = None) -> str:
    changed_items = changed_items or set()
    lines = [f"\\sectionTitle{{{SECTION_LABELS[language]['skills']}}}{{\\faTasks}}", "\\begin{keywords}"]
    for category in categories:
        rendered = []
        for item in category["items"]:
            text = to_latex(item)
            rendered.append(_highlight(text) if (category["category"], item) in changed_items else text)
        items = ", ".join(rendered)
        lines.append(f"        \\keywordsentry{{{to_latex(category['category'])}}}{{{items}}}")
    lines.append("    \\end{keywords}")
    return "\n".join(lines) + "\n"

def render_experience(entries: list[dict], language: str = "en", changed_bullets: set[tuple[str, int]] | None = None) -> str:
    changed_bullets = changed_bullets or set()
    lines = [f"\\sectionTitle{{{SECTION_LABELS[language]['experience']}}}{{\\faSuitcase}}", "\\begin{experiences}", ""]
    for n, entry in enumerate(entries):
        if n: lines += ["  \\emptySeparator", ""]
        rendered_bullets = []
        for i, bullet in enumerate(entry["bullets"]):
            text = to_latex(bullet)
            rendered_bullets.append(_highlight(text) if (entry["id"], i) in changed_bullets else text)
        item_lines = "\n".join(f"                        \\item {b}" for b in rendered_bullets)
        lines += [
            "  \\experience",
            f"    {{{entry['start']}}}     {{{to_latex(entry['title'])}}}{{{to_latex(entry['company'])}}}{{{to_latex(entry['location'])}}}",
            f"    {{{entry['end']}}}     {{",
            "                      \\begin{itemize}",
            item_lines,
            "                      \\end{itemize}",
            "                    }",
            "                    {}",
            "",
        ]
    lines.append("\\end{experiences}")
    return "\n".join(lines) + "\n"

def _cv_front_matter() -> str:
    """The identity chrome (name, tagline, photo, socialinfo, bibliography, \\makecvheader) is identical across
    languages and resume types, so it's captured once from the canonical English cv.tex rather than duplicated."""
    text = (settings.cv_template_root / "cv.tex").read_text(encoding="utf-8")
    return text[:text.index("\\input{section_headline}")]

def render_document(resume_type: str) -> str:
    """Builds cv.tex's \\input list. Working-student resumes lead with education (recency/relevance to an
    active-studies candidate); full-time resumes lead with experience."""
    education = "\t\\input{section_scolarite}\t\t\t\t% Section scolarité\n"
    experience = "\t\\input{section_experience_short}\t\t% Section expérience\n"
    ordered = [education, experience] if resume_type == "workstudent" else [experience, education]
    body = [
        "\t\\input{section_headline}\n",
        "\t\\input{section_competences}\t\t\t\t% Section compétence\n",
        *ordered,
        "\t\\input{section_references}\t\t\t\t% Section références\n",
        "\t\\input{section_interets}\t\t\t\t% Section intérêts\n",
        "\n\\end{document}\n",
    ]
    return _cv_front_matter() + "".join(body)

def render_cv(application_id: int, output_root: Path, summary: str, categories: list[dict], entries: list[dict], resume_type: str = "fulltime", language: str = "en", baseline: TemplateResume | None = None) -> Path:
    """Copies the language-appropriate cv/ template into the application's artifact folder, swaps in the tailored
    sections plus a freshly ordered cv.tex, and returns the folder ready for `lualatex cv.tex`. When `baseline` (the
    candidate's original resume) is given, changed bullets/summary/skill items are highlighted in yellow for preview."""
    target = output_root / str(application_id) / "cv"
    if target.exists(): shutil.rmtree(target)
    shutil.copytree(_template_root(language), target)
    marks = diff_marks(baseline, summary, categories, entries) if baseline else None
    (target / "section_headline.tex").write_text(render_headline(summary, changed=bool(marks and marks["summary"])), encoding="utf-8")
    (target / "section_competences.tex").write_text(render_competences(categories, language, marks["skills"] if marks else None), encoding="utf-8")
    (target / "section_experience_short.tex").write_text(render_experience(entries, language, marks["bullets"] if marks else None), encoding="utf-8")
    (target / "cv.tex").write_text(render_document(resume_type), encoding="utf-8")
    return target
