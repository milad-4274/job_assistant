from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field

class Status(str, Enum):
    DRAFT="DRAFT"; AWAITING_RESUME_APPROVAL="AWAITING_RESUME_APPROVAL"; RESUME_PREVIEW="RESUME_PREVIEW"; AWAITING_COVER_BRIEF_APPROVAL="AWAITING_COVER_BRIEF_APPROVAL"; COVER_PREVIEW="COVER_PREVIEW"; READY="READY"; NEEDS_REVIEW="NEEDS_REVIEW"
class ProfileCreate(BaseModel): resume_text: str = Field(min_length=20)
class IdentityUpdate(BaseModel): identity: dict[str, str]
ResumeType = Literal["fulltime", "workstudent"]
Language = Literal["en", "de"]
class ApplicationCreate(BaseModel):
    profile_id: int; job_description: str = Field(min_length=20); company: str | None=None; role: str | None=None; source_url: str | None=None; notes: str | None=Field(default=None, max_length=4000)
    resume_type: ResumeType = "fulltime"; language: Language = "en"; availability: str | None=Field(default=None, max_length=200)
class Requirement(BaseModel): text: str; classification: str; evidence_ids: list[str]=[]; weight: float
class MatchReport(BaseModel): score: int; requirements: list[Requirement]; strengths: list[str]; gaps: list[str]; formula: str
class Change(BaseModel): id: str; kind: str; before: str | None=None; after: str; evidence_ids: list[str]; category: str | None=None; selected: bool=True
class ExperienceDecision(BaseModel): experience_id: str; include: bool=True
class Proposal(BaseModel): summary_change_percent: float; changes: list[Change]; experience_order: list[ExperienceDecision]=[]; compliant: bool; violations: list[str]=[]
class ResumeApproval(BaseModel): approved_change_ids: list[str]; experience_order: list[ExperienceDecision] | None=None; comment: str | None=None
class NotesUpdate(BaseModel): notes: str = Field(default="", max_length=4000)
class CoverBriefApproval(BaseModel): approved: bool; tone: str | None=None; comment: str | None=None
class RefineRequest(BaseModel): feedback: str = Field(min_length=3, max_length=2000)
class CompanyFactsUpdate(BaseModel): facts: dict[str, str]
TrackerStatus = Literal["pending", "interviewing", "offer", "accepted", "rejected", "withdrawn"]
class TrackerUpdate(BaseModel): applied: bool; status: TrackerStatus; note: str | None = Field(default=None, max_length=2000)

# These schemas are sent directly to the OpenAI SDK for Structured Outputs.
class AIRequirement(BaseModel):
    text: str
    importance: Literal["must", "preferred", "responsibility", "terminology"]
    classification: Literal["supported", "partially_supported", "not_supported", "not_in_source"]
    evidence_ids: list[str] = []

class AIChange(BaseModel):
    id: str
    kind: Literal["bullet", "skill", "skill_category", "summary"]
    before: str | None = None
    after: str
    evidence_ids: list[str] = []
    category: str | None = None

class AIExperienceDecision(BaseModel):
    experience_id: str
    include: bool

class AIJobFacts(BaseModel):
    """Facts pulled from the job posting text only - every field stays "" when the posting doesn't state it; never guessed."""
    company_name: str = ""
    company_city: str = ""
    company_address: str = ""
    job_title: str = ""
    job_city: str = ""
    recipient_first_name: str = ""
    recipient_last_name: str = ""
    recipient_title: str = ""

class AIAnalysis(BaseModel):
    requirements: list[AIRequirement]
    changes: list[AIChange]
    experience_order: list[AIExperienceDecision] = []
    job_facts: AIJobFacts = AIJobFacts()

class AICoverLetter(BaseModel):
    paragraphs: list[str]
    paragraph_evidence: list[list[str]]
