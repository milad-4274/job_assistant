import hashlib
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from . import cover_letter_template, cv_template
from .core import settings
from .db import Base, engine, get_db
from .domain import ApplicationCreate, Change, CoverBriefApproval, ExperienceDecision, NotesUpdate, ProfileCreate, ResumeApproval, Status
from .guards import validate_changes
from .lang import detect_language
from .models import Application, Approval, Artifact, Profile
from .rendering import compile_lualatex
from .ai import AIUnavailable, TailoringAI
from .services import analyze, cover_brief, evidence_ledger

app=FastAPI(title="Job Application Tailor",version="0.1.0")
app.add_middleware(CORSMiddleware,allow_origins=settings.cors_origins.split(","),allow_methods=["*"],allow_headers=["*"])
@app.on_event("startup")
def startup(): Base.metadata.create_all(engine)
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/api/v1/cv-template/seed")
def cv_template_seed(): return {"text":cv_template.seed_text(cv_template.load_template())}
@app.post("/api/v1/profiles",status_code=201)
def create_profile(body: ProfileCreate, db: Session=Depends(get_db)):
    value=Profile(name=body.name,resume_text=body.resume_text); db.add(value); db.commit(); db.refresh(value); return {"id":value.id,"name":value.name}
@app.post("/api/v1/applications",status_code=201)
def create_application(body: ApplicationCreate, db: Session=Depends(get_db)):
    profile=db.get(Profile,body.profile_id)
    if not profile: raise HTTPException(404,"Profile not found")
    resume=cv_template.parse_comprehensive(profile.resume_text)
    report,proposal,analysis_source=analyze(resume,body.job_description,body.notes or "",body.resume_type,body.language,body.availability)
    analysis=report.model_dump() | {"source":analysis_source}
    value=Application(**body.model_dump(),status=Status.AWAITING_RESUME_APPROVAL.value,analysis=analysis,proposal=proposal.model_dump())
    db.add(value); db.commit(); db.refresh(value); return {"id":value.id,"status":value.status}
@app.post("/api/v1/applications/{application_id}/reanalyze")
def reanalyze(application_id:int,body:NotesUpdate,db:Session=Depends(get_db)):
    a=application_or_404(application_id,db)
    if a.status != Status.AWAITING_RESUME_APPROVAL.value: raise HTTPException(409,"Notes can only be added before the resume is approved")
    profile=db.get(Profile,a.profile_id)
    resume=cv_template.parse_comprehensive(profile.resume_text)
    report,proposal,analysis_source=analyze(resume,a.job_description,body.notes,a.resume_type,a.language,a.availability)
    a.notes=body.notes; a.analysis=report.model_dump() | {"source":analysis_source}; a.proposal=proposal.model_dump(); db.commit()
    return {"status":a.status,"analysis":a.analysis,"proposal":a.proposal}
def _final_language_check(summary:str, categories:list[dict], entries:list[dict], language:str) -> list[str]:
    """Re-checks the fully assembled resume content - after the human's selection is baked in - for anything
    still in the wrong language, so a mismatch is recorded in the approval audit trail even if it slipped
    past the proposal-time advisory warnings (e.g. because the candidate deselected a provided translation)."""
    out=[]
    detected=detect_language(summary)
    if detected and detected != language: out.append(f"final summary appears to be written in {detected}, not {language}")
    for category in categories:
        detected=detect_language(category["category"])
        if detected and detected != language: out.append(f"final skill category '{category['category']}' appears to be written in {detected}, not {language}")
    for entry in entries:
        for i,bullet in enumerate(entry["bullets"], 1):
            detected=detect_language(bullet)
            if detected and detected != language: out.append(f"final {entry['id']}B{i} appears to be written in {detected}, not {language}")
    return out
def _validate_letter(draft, valid_ids:set[str], language:str) -> None:
    if len(draft.paragraphs) != len(draft.paragraph_evidence): raise AIUnavailable("Letter citations do not align with its paragraphs")
    if any(not citations or not set(citations).issubset(valid_ids) for citations in draft.paragraph_evidence): raise AIUnavailable("Letter contains uncited or invalid factual content")
    if any(detect_language(p) not in ("",language) for p in draft.paragraphs): raise AIUnavailable(f"Letter contains text not written in the requested language ({language})")
def application_or_404(application_id:int,db:Session):
    value=db.get(Application,application_id)
    if not value: raise HTTPException(404,"Application not found")
    return value
@app.get("/api/v1/applications/{application_id}")
def get_application(application_id:int,db:Session=Depends(get_db)):
    a=application_or_404(application_id,db); return {"id":a.id,"status":a.status,"company":a.company,"role":a.role,"resume_type":a.resume_type,"language":a.language,"availability":a.availability}
@app.get("/api/v1/applications/{application_id}/resume-structure")
def get_resume_structure(application_id:int,db:Session=Depends(get_db)):
    a=application_or_404(application_id,db); profile=db.get(Profile,a.profile_id)
    resume=cv_template.parse_comprehensive(profile.resume_text)
    return {"summary":resume.summary,"skills":resume.skills,"experiences":resume.experiences}
@app.get("/api/v1/applications/{application_id}/analysis")
def get_analysis(application_id:int,db:Session=Depends(get_db)): return application_or_404(application_id,db).analysis
@app.get("/api/v1/applications/{application_id}/proposal")
def get_proposal(application_id:int,db:Session=Depends(get_db)): return application_or_404(application_id,db).proposal
@app.post("/api/v1/applications/{application_id}/resume-approval")
def approve_resume(application_id:int,body:ResumeApproval,db:Session=Depends(get_db)):
    a=application_or_404(application_id,db)
    if a.status != Status.AWAITING_RESUME_APPROVAL.value: raise HTTPException(409,"Resume approval is not currently allowed")
    choices={c["id"] for c in a.proposal["changes"]}; invalid=set(body.approved_change_ids)-choices
    if invalid: raise HTTPException(422,"Unknown proposed changes")
    profile=db.get(Profile,a.profile_id)
    resume=cv_template.parse_comprehensive(profile.resume_text)
    selected_changes=[Change(**c) for c in a.proposal["changes"] if c["id"] in body.approved_change_ids]
    experience_order=body.experience_order if body.experience_order is not None else [ExperienceDecision(**d) for d in a.proposal.get("experience_order",[])]
    # Guard violations are advisory, not blocking: an explicit human selection is the final word, but the override is recorded.
    summary,categories,entries=cv_template.apply_tailoring(resume,selected_changes,experience_order)
    violations=validate_changes(selected_changes,set(evidence_ledger(resume,a.notes or "")),canonical_summary=resume.summary,source_text=cv_template.flatten_text(resume,a.notes or ""),language=a.language)+_final_language_check(summary,categories,entries,a.language)
    db.add(Approval(application_id=a.id,kind="resume",decision=body.model_dump() | {"overridden_warnings":violations}))
    cv_dir=cv_template.render_cv(a.id,settings.artifact_root,summary,categories,entries,a.resume_type,a.language)
    tex_checksum=hashlib.sha256((cv_dir/"cv.tex").read_bytes()).hexdigest()
    db.add(Artifact(application_id=a.id,kind="resume_tex",path=str(cv_dir/"cv.tex"),checksum=tex_checksum))
    try:
        pdf_path,pdf_checksum=compile_lualatex(cv_dir,"cv.tex"); db.add(Artifact(application_id=a.id,kind="resume_pdf",path=pdf_path,checksum=pdf_checksum))
    except RuntimeError as error:
        a.status=Status.NEEDS_REVIEW.value; db.commit(); raise HTTPException(500,f"Resume rendering failed: {error}")
    a.cover_brief=cover_brief(a.analysis,a.resume_type); a.status=Status.AWAITING_COVER_BRIEF_APPROVAL.value; db.commit()
    return {"status":a.status,"cover_brief":a.cover_brief}
@app.get("/api/v1/applications/{application_id}/cover-brief")
def get_cover_brief(application_id:int,db:Session=Depends(get_db)): return application_or_404(application_id,db).cover_brief
@app.post("/api/v1/applications/{application_id}/cover-brief-approval")
def approve_cover(application_id:int,body:CoverBriefApproval,db:Session=Depends(get_db)):
    a=application_or_404(application_id,db)
    if a.status != Status.AWAITING_COVER_BRIEF_APPROVAL.value: raise HTTPException(409,"Cover brief approval is not currently allowed")
    db.add(Approval(application_id=a.id,kind="cover_brief",decision=body.model_dump()))
    if not body.approved: db.commit(); return {"status":a.status,"message":"Brief remains pending"}
    profile=db.get(Profile,a.profile_id); resume=cv_template.parse_comprehensive(profile.resume_text); ledger=evidence_ledger(resume,a.notes or "")
    brief=dict(a.cover_brief)
    if body.tone: brief["tone"]=body.tone
    if body.comment: brief["approach"]=body.comment
    valid_ids=set(ledger)
    try:
        draft=TailoringAI().cover_letter(profile.name,a.job_description,brief,ledger,a.resume_type,a.language,a.availability)
        try:
            _validate_letter(draft,valid_ids,a.language)
        except AIUnavailable:
            draft=TailoringAI().cover_letter(profile.name,a.job_description,brief,ledger,a.resume_type,a.language,a.availability,strict_language=True)
            _validate_letter(draft,valid_ids,a.language)
    except AIUnavailable as error:
        a.status=Status.NEEDS_REVIEW.value; db.commit(); raise HTTPException(422,f"Cover letter needs review: {error}")
    letter_dir=cover_letter_template.render_letter(a.id,settings.artifact_root,a.company or "",draft.paragraphs,a.language)
    tex_checksum=hashlib.sha256((letter_dir/"information.tex").read_bytes()).hexdigest()
    db.add(Artifact(application_id=a.id,kind="cover_letter_tex",path=str(letter_dir/"information.tex"),checksum=tex_checksum))
    try:
        pdf_path,pdf_checksum=compile_lualatex(letter_dir,"main.tex"); db.add(Artifact(application_id=a.id,kind="cover_letter_pdf",path=pdf_path,checksum=pdf_checksum))
    except RuntimeError as error:
        a.status=Status.NEEDS_REVIEW.value; db.commit(); raise HTTPException(500,f"Cover rendering failed: {error}")
    a.status=Status.READY.value; db.commit(); return {"status":a.status}
@app.get("/api/v1/applications/{application_id}/artifacts")
def artifacts(application_id:int,db:Session=Depends(get_db)):
    application_or_404(application_id,db); return [{"id":x.id,"kind":x.kind,"path":x.path,"checksum":x.checksum} for x in db.query(Artifact).filter_by(application_id=application_id).all()]
@app.get("/api/v1/artifacts/{artifact_id}/download")
def download(artifact_id:int,db:Session=Depends(get_db)):
    item=db.get(Artifact,artifact_id)
    if not item or not Path(item.path).exists(): raise HTTPException(404,"Artifact not found")
    media_type="application/pdf" if item.path.endswith(".pdf") else "application/x-tex"
    return FileResponse(item.path,filename=Path(item.path).name,media_type=media_type)
