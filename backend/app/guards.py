import re
from difflib import SequenceMatcher
from .domain import Change, Proposal

def summary_change_percent(before: str, after: str) -> float:
    """The changed-word ratio is relative to canonical summary words."""
    original, candidate = before.split(), after.split()
    if not original: return 100.0 if candidate else 0.0
    same = sum(block.size for block in SequenceMatcher(a=original, b=candidate).get_matching_blocks())
    return round((1 - same / len(original)) * 100, 2)

def validate_changes(changes: list[Change], evidence: set[str], canonical_summary: str="", source_text: str="", language: str="en") -> list[str]:
    errors=[]
    for change in changes:
        if not change.evidence_ids or not set(change.evidence_ids).issubset(evidence): errors.append(f"{change.id}: unsupported evidence")
        if change.kind == "title" and "|" not in change.after: errors.append(f"{change.id}: aliases must retain the official title and use |")
        if change.kind == "skill":
            skills=[skill.strip() for skill in change.after.split(",") if skill.strip()]
            if any(skill.lower() not in source_text.lower() for skill in skills): errors.append(f"{change.id}: skill is not in source inventory")
        # Word-overlap comparison is meaningless once the summary is being translated into another language.
        if change.kind == "summary" and language == "en" and summary_change_percent(change.before or canonical_summary, change.after) > 40: errors.append(f"{change.id}: summary exceeds 40% changed words")
    return errors

def escape_latex(value: str) -> str:
    replacements={"\\":r"\textbackslash{}", "~":r"\textasciitilde{}", "^":r"\textasciicircum{}"}
    return re.sub(r"([#$%&_{}~^\\])", lambda m: replacements.get(m.group(1), "\\" + m.group(1)), value)
