import re
from . import cv_template
from .cv_template import TemplateResume
from .domain import Change, ExperienceDecision, MatchReport, Proposal, Requirement
from .guards import validate_changes
from .ai import AIUnavailable, TailoringAI

STOP={"and","the","with","for","that","this","from","your","will","are","our","you","years","work","experience","required","preferred","have","their","into","using","role","team"}
def tokens(text: str) -> list[str]: return [x.lower() for x in re.findall(r"[A-Za-z][A-Za-z+#.-]{2,}", text) if x.lower() not in STOP]
def evidence_ledger(resume: TemplateResume, notes: str = "") -> dict[str,str]: return cv_template.evidence_ledger(resume, notes)

def _default_order(resume: TemplateResume) -> list[ExperienceDecision]:
    return [ExperienceDecision(experience_id=e["id"], include=True, order=i) for i, e in enumerate(resume.experiences)]

def analyze(resume: TemplateResume, job: str, notes: str = "") -> tuple[MatchReport, Proposal, str]:
    ledger=evidence_ledger(resume, notes); source_text=cv_template.flatten_text(resume, notes); job_tokens=list(dict.fromkeys(tokens(job)))[:24]
    try:
        ai_output=TailoringAI().analysis(cv_template.describe_for_ai(resume), job, ledger, notes)
        requirements=[]
        valid_ids=set(ledger)
        for item in ai_output.requirements[:20]:
            citations=[key for key in item.evidence_ids if key in valid_ids]
            classification=item.classification if citations or item.classification in {"not_supported", "not_in_source"} else "not_in_source"
            requirements.append(Requirement(text=item.text,classification=classification,evidence_ids=citations,weight={"must":.60,"responsibility":.25,"preferred":.10,"terminology":.05}[item.importance]))
        changes=[Change(**item.model_dump()) for item in ai_output.changes[:16]]
        valid_experience_ids={e["id"] for e in resume.experiences}
        decided=[ExperienceDecision(experience_id=d.experience_id,include=d.include,order=d.order) for d in ai_output.experience_order if d.experience_id in valid_experience_ids]
        decided_ids={d.experience_id for d in decided}
        next_order=max((d.order for d in decided), default=-1)+1
        for entry in resume.experiences:
            if entry["id"] not in decided_ids:
                decided.append(ExperienceDecision(experience_id=entry["id"],include=True,order=next_order)); next_order+=1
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
        proposal.violations=validate_changes(proposal.changes,set(ledger),canonical_summary=resume.summary,source_text=source_text); proposal.compliant=not proposal.violations
        return report,proposal,source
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
    return report,proposal,source

def cover_brief(report: dict) -> dict:
    return {"tone":"clear, professional, and evidence-led","approach":"Connect the strongest supported requirements to specific resume evidence.","key_messages":report.get("strengths",[])[:3],"cautions":["Do not claim gaps as experience.","Do not promise outcomes."],"suggestions":["Use a concise three-paragraph letter."]}
