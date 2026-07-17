import re
import shutil
from datetime import date
from pathlib import Path
from .core import settings
from .guards import escape_latex

IDENTITY_FIELDS = ["name", "email", "phone", "website", "github", "linkedin"]
RECIPIENT_FIELDS = ["recipientfirstname", "recipientlastname", "recipientprefix", "recipienttitle"]
COMPANY_FIELDS = ["company", "companyaddress", "companycity", "companystate", "companyzipcode"]
_EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_DE_MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]

def _template_root(language: str) -> Path:
    return settings.cover_letter_template_root_de if language == "de" else settings.cover_letter_template_root

def _letter_date(language: str) -> str:
    """Computed in Python rather than left to LaTeX's \\today, which doesn't localize without pulling in babel."""
    today = date.today()
    if language == "de": return f"{today.day}. {_DE_MONTHS[today.month - 1]} {today.year}"
    return f"{_EN_MONTHS[today.month - 1]} {today.day}, {today.year}"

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

def recipient_fields(job_facts: dict[str, str]) -> dict[str, str]:
    """Maps the app's job_facts (company_name/company_city/company_address/recipient_first_name/recipient_last_name/recipient_title) onto this template's own field names."""
    job_facts = job_facts or {}
    return {
        "recipientfirstname": job_facts.get("recipient_first_name", ""),
        "recipientlastname": job_facts.get("recipient_last_name", ""),
        "recipientprefix": "",
        "recipienttitle": job_facts.get("recipient_title", ""),
        "companyaddress": job_facts.get("company_address", ""),
        "companycity": job_facts.get("company_city", ""),
        "companystate": "",
        "companyzipcode": "",
    }

def render_information(identity: dict[str, str], company: str, recipient: dict[str, str] | None, paragraphs: list[str], language: str = "en") -> str:
    recipient = recipient or {}
    lines = [f"\\newcommand*\\{field}{{{_field(identity.get(field, ''))}}}" for field in IDENTITY_FIELDS]
    lines.append(f"\\newcommand*\\letterdate{{{_letter_date(language)}}}")
    lines.append("")
    lines += [f"\\newcommand*\\{field}{{{_field(recipient.get(field, ''))}}}" for field in RECIPIENT_FIELDS]
    lines.append(f"\\newcommand*\\company{{{_field(company)}}}")
    lines += [f"\\newcommand*\\{field}{{{_field(recipient.get(field, ''))}}}" for field in COMPANY_FIELDS if field != "company"]
    lines.append("")
    body = "\n\n".join(escape_latex(p) for p in paragraphs)
    lines.append(f"\\newcommand*\\letter{{\n{body}\n}}")
    return "\n".join(lines) + "\n"

def render_letter(application_id: int, output_root: Path, identity: dict[str, str], company: str, recipient: dict[str, str] | None, paragraphs: list[str], language: str = "en") -> Path:
    """Copies the language-appropriate cover_letter/ template into the application's artifact folder and swaps in this application's information.tex."""
    target = output_root / str(application_id) / "cover_letter"
    if target.exists(): shutil.rmtree(target)
    shutil.copytree(_template_root(language), target)
    (target / "information.tex").write_text(render_information(identity, company, recipient, paragraphs, language), encoding="utf-8")
    return target
