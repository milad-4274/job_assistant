import re
import shutil
from pathlib import Path
from .core import settings
from .guards import escape_latex

IDENTITY_FIELDS = ["name", "email", "phone", "website", "github", "linkedin"]
RECIPIENT_FIELDS = ["recipientfirstname", "recipientlastname", "recipientprefix", "recipienttitle"]
COMPANY_FIELDS = ["company", "companyaddress", "companycity", "companystate", "companyzipcode"]

def parse_identity() -> dict[str, str]:
    """Reads the candidate's fixed contact details from the template's information.tex. Fields left commented out (e.g. no personal website) fall back to the template's own \\empty sentinel."""
    text = (settings.cover_letter_template_root / "information.tex").read_text(encoding="utf-8")
    found = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("%"): continue
        match = re.match(r"\\newcommand\*?\\(\w+)\{([^{}]*)\}", line)
        if match and match.group(1) in IDENTITY_FIELDS:
            found[match.group(1)] = match.group(2).strip()
    return {field: found.get(field, "") for field in IDENTITY_FIELDS}

def _field(value: str) -> str:
    return escape_latex(value) if value else "\\empty"

def render_information(identity: dict[str, str], company: str, paragraphs: list[str]) -> str:
    lines = [f"\\newcommand*\\{field}{{{_field(identity.get(field, ''))}}}" for field in IDENTITY_FIELDS]
    lines.append("")
    lines += [f"\\newcommand*\\{field}{{\\empty}}" for field in RECIPIENT_FIELDS]
    lines.append(f"\\newcommand*\\company{{{_field(company)}}}")
    lines += [f"\\newcommand*\\{field}{{\\empty}}" for field in COMPANY_FIELDS if field != "company"]
    lines.append("")
    body = "\n\n".join(escape_latex(p) for p in paragraphs)
    lines.append(f"\\newcommand*\\letter{{\n{body}\n}}")
    return "\n".join(lines) + "\n"

def render_letter(application_id: int, output_root: Path, company: str, paragraphs: list[str]) -> Path:
    """Copies the cover_letter/ template into the application's artifact folder and swaps in this application's information.tex."""
    target = output_root / str(application_id) / "cover_letter"
    if target.exists(): shutil.rmtree(target)
    shutil.copytree(settings.cover_letter_template_root, target)
    (target / "information.tex").write_text(render_information(parse_identity(), company, paragraphs), encoding="utf-8")
    return target
