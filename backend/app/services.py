import re
from . import cv_template
from .cv_template import TemplateResume
from .domain import Change, ExperienceDecision, MatchReport, Proposal, Requirement
from .guards import validate_changes
from .lang import detect_language
from .ai import AIUnavailable, TailoringAI

STOP={"and","the","with","for","that","this","from","your","will","are","our","you","years","work","experience","required","preferred","have","their","into","using","role","team"}
def tokens(text: str) -> list[str]: return [x.lower() for x in re.findall(r"[A-Za-z][A-Za-z+#.-]{2,}", text) if x.lower() not in STOP]
def evidence_ledger(resume: TemplateResume, notes: str = "") -> dict[str,str]: return cv_template.evidence_ledger(resume, notes)

def _default_order(resume: TemplateResume) -> list[ExperienceDecision]:
    return [ExperienceDecision(experience_id=e["id"], include=True) for e in resume.experiences]

def _extract(ai_output, ledger: dict[str, str], resume: TemplateResume) -> tuple[list[Requirement], list[Change], list[ExperienceDecision]]:
    valid_ids=set(ledger)
    requirements=[]
    for item in ai_output.requirements[:20]:
        citations=[key for key in item.evidence_ids if key in valid_ids]
        classification=item.classification if citations or item.classification in {"not_supported", "not_in_source"} else "not_in_source"
        requirements.append(Requirement(text=item.text,classification=classification,evidence_ids=citations,weight={"must":.60,"responsibility":.25,"preferred":.10,"terminology":.05}[item.importance]))
    changes=[Change(**item.model_dump()) for item in ai_output.changes[:16]]
    valid_experience_ids={e["id"] for e in resume.experiences}
    decided=[ExperienceDecision(experience_id=d.experience_id,include=d.include) for d in ai_output.experience_order if d.experience_id in valid_experience_ids]
    decided_ids={d.experience_id for d in decided}
    for entry in resume.experiences:
        if entry["id"] not in decided_ids:
            decided.append(ExperienceDecision(experience_id=entry["id"],include=True))
    return requirements, changes, decided

def _language_violations(changes: list[Change], language: str) -> list[str]:
    """Flags any summary/bullet change whose text doesn't match the requested resume language - the same
    advisory mechanism as guards.validate_changes, so a mismatch is surfaced (unselected by default) rather
    than silently shipped, without hard-blocking a human's explicit override."""
    violations=[]
    for c in changes:
        if c.kind in ("summary", "bullet", "skill_category"):
            detected=detect_language(c.after)
            if detected and detected != language: violations.append(f"{c.id}: text appears to be written in {detected}, not the requested {language}")
    return violations

def _missing_coverage(resume: TemplateResume, changes: list[Change], decided: list[ExperienceDecision], resume_type: str, language: str) -> list[str]:
    """The AI is free to skip tailoring a bullet or skill category it has nothing to improve, which is fine
    for English output but leaves untouched content in the pool's original language when a translation is
    required. Likewise it can (incorrectly) skip rewriting the summary. All of these must always be covered
    when framing or language differs from the base pool, so this reports exactly what's missing to drive a
    targeted retry."""
    missing=[]
    if (resume_type == "workstudent" or language != "en") and not any(c.kind == "summary" for c in changes):
        missing.append("a kind=\"summary\" change")
    if language != "en":
        translated_ids={c.id for c in changes if c.kind == "bullet"}
        included_ids={d.experience_id for d in decided if d.include}
        for entry in resume.experiences:
            if entry["id"] not in included_ids: continue
            for bullet in entry["bullets"]:
                if bullet["id"] not in translated_ids: missing.append(f"a translated kind=\"bullet\" change for {bullet['id']}")
        translated_categories={c.before for c in changes if c.kind == "skill_category"}
        for category in resume.skills:
            if category["category"] not in translated_categories: missing.append(f"a kind=\"skill_category\" translation for the '{category['category']}' category (before=\"{category['category']}\")")
    return missing

def analyze(resume: TemplateResume, job: str, notes: str = "", resume_type: str = "fulltime", language: str = "en", availability: str | None = None) -> tuple[MatchReport, Proposal, str, dict]:
    ledger=evidence_ledger(resume, notes); source_text=cv_template.flatten_text(resume, notes); job_tokens=list(dict.fromkeys(tokens(job)))[:24]
    lang_violations: list[str]=[]
    job_facts: dict={}
    try:
        ai_output=TailoringAI().analysis(cv_template.describe_for_ai(resume), job, ledger, notes, resume_type, language, availability)
        requirements,changes,decided=_extract(ai_output, ledger, resume)
        job_facts=ai_output.job_facts.model_dump()
        lang_violations=_language_violations(changes, language)
        missing=_missing_coverage(resume, changes, decided, resume_type, language)
        if lang_violations or missing:
            hint="; ".join(lang_violations+missing)
            ai_output=TailoringAI().analysis(cv_template.describe_for_ai(resume), job, ledger, notes, resume_type, language, availability, strict_language=True, retry_hint=hint)
            requirements,changes,decided=_extract(ai_output, ledger, resume)
            job_facts=ai_output.job_facts.model_dump()
            lang_violations=_language_violations(changes, language)
            missing=_missing_coverage(resume, changes, decided, resume_type, language)
            lang_violations += [f"missing: {m} - not provided even after a retry, original-language text was kept" for m in missing]
        source="openai"
    except AIUnavailable:
        requirements=[]
        changes=[]
        decided=_default_order(resume)
        source="local fallback (OPENAI_API_KEY not configured or AI unavailable)"
    if requirements:
        total=sum(r.weight for r in requirements)
        credit=sum(r.weight * (1 if r.classification=="supported" else .5 if r.classification=="partially_supported" else 0) for r in requirements)
        score=round(100*credit/max(total,.01))
        strength=[r.text for r in requirements if r.classification in {"supported","partially_supported"}][:6]
        gaps=[r.text for r in requirements if r.classification not in {"supported","partially_supported"}][:8]
        report=MatchReport(score=score,requirements=requirements,strengths=strength,gaps=gaps,formula="Weighted evidence coverage: must-have 60%, responsibilities 25%, preferred 10%, terminology 5%.")
        proposal=Proposal(summary_change_percent=0,changes=changes,experience_order=decided,compliant=True)
        proposal.violations=validate_changes(proposal.changes,set(ledger),canonical_summary=resume.summary,source_text=source_text,language=language)+lang_violations; proposal.compliant=not proposal.violations
        return report,proposal,source,job_facts
    requirements=[]
    for word in job_tokens:
        hits=[key for key,value in ledger.items() if word in value.lower()]
        state="supported" if hits else "not_in_source"
        requirements.append(Requirement(text=word, classification=state, evidence_ids=hits, weight=1.0))
    supported=sum(1 for r in requirements if r.classification=="supported")
    score=round(100*supported/max(1,len(requirements)))
    strength=[r.text for r in requirements if r.classification=="supported"][:6]
    gaps=[r.text for r in requirements if r.classification!="supported"][:8]
    report=MatchReport(score=score, requirements=requirements, strengths=strength, gaps=gaps, formula="100 × supported extracted requirements ÷ extracted requirements; configurable weights are reserved for the worker workflow.")
    bullet_ids={b["id"] for e in resume.experiences for b in e["bullets"]}
    changes=[]
    for eid,line in ledger.items():
        if eid in bullet_ids and any(word in line.lower() for word in strength):
            changes.append(Change(id=eid,kind="bullet",before=line,after=line,evidence_ids=[eid]))
    proposal=Proposal(summary_change_percent=0,changes=changes[:8],experience_order=decided,compliant=True)
    proposal.violations=validate_changes(proposal.changes,set(ledger),canonical_summary=resume.summary,source_text=source_text); proposal.compliant=not proposal.violations
    return report,proposal,source,job_facts

def refine_resume(resume: TemplateResume, job: str, notes: str, feedback: str, resume_type: str = "fulltime", language: str = "en", availability: str | None = None) -> tuple[str, list[dict], list[dict]]:
    """Re-runs the tailoring AI with the candidate's feedback on the current draft folded into the notes, then re-applies
    every returned change (no selection step here - past initial approval, refinement is a direct instruction to act on)."""
    ledger=evidence_ledger(resume, notes)
    combined_notes=(notes + "\n\n" if notes else "") + f"USER FEEDBACK ON THE CURRENT TAILORED DRAFT (address this while staying evidence-grounded): {feedback}"
    ai_output=TailoringAI().analysis(cv_template.describe_for_ai(resume), job, ledger, combined_notes, resume_type, language, availability)
    _,changes,decided=_extract(ai_output, ledger, resume)
    return cv_template.apply_tailoring(resume, changes, decided)

def cover_brief(report: dict, resume_type: str = "fulltime") -> dict:
    approach="Connect the strongest supported requirements to specific resume evidence."
    if resume_type == "workstudent": approach += " Make clear early on that this is a working-student application from an active student."
    return {"tone":"clear, professional, and evidence-led","approach":approach,"key_messages":report.get("strengths",[])[:3],"cautions":["Do not claim gaps as experience.","Do not promise outcomes."],"suggestions":["Use a concise three-paragraph letter."]}
