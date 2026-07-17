"""OpenAI integration. The key remains server-side and is never returned by an API route."""
from openai import OpenAI
from .core import settings
from .domain import AIAnalysis, AICoverLetter

class AIUnavailable(RuntimeError): pass

class TailoringAI:
    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise AIUnavailable("OPENAI_API_KEY is not configured")
        self.client = OpenAI(api_key=settings.openai_api_key)

    def analysis(self, resume: str, job_description: str, ledger: dict[str, str], notes: str = "") -> AIAnalysis:
        response = self.client.responses.parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": "You are a truthful job-application analyst tailoring a candidate's resume for one job. Return only the requested structured data. Never infer missing skills, employers, dates, metrics, responsibilities, or achievements beyond the evidence ledger. The evidence ledger holds a summary line (SUM), skill entries (K-ids), resume bullets (X<experience>B<bullet> ids), and candidate-confirmed notes (N-ids); all are equally valid evidence to cite. Every supported/partially-supported requirement and every proposed change must cite one or more exact evidence IDs.\n\nThe candidate has more experience entries than any single resume needs. Use experience_order to choose which experience ids to include and in what order (most relevant first) - omit entries that don't help this application; entries you don't mention stay included in their original order.\n\nFor changes: kind=\"summary\" rewrites the summary (evidence_ids should include SUM). kind=\"skill\" adds one evidence-backed skill not already listed; set category to an existing skill category name to file it there, or a new short category name to create one. kind=\"bullet\" either tightens/reorders an existing bullet - set id to that bullet's exact X..B.. id - or contributes a wholly new bullet backed by a candidate note or another true fact; for a new bullet, use a fresh id (e.g. NEWB1) and set category to the experience id (e.g. X2) it belongs under. Do not invent claims beyond the ledger. Keep a summary change within 40% of its source words."},
                {"role": "user", "content": f"JOB DESCRIPTION:\n{job_description}\n\nCANDIDATE'S EXPERIENCE POOL (structured; ids in brackets):\n{resume}\n\nCANDIDATE NOTES (additional truthful context not yet reflected as a bullet):\n{notes or '(none provided)'}\n\nEVIDENCE LEDGER (the only allowable evidence citations):\n{ledger}\n\nExtract the most material requirements, classify evidence coverage, choose and order the most relevant experience entries via experience_order, and propose only evidence-backed changes."},
            ],
            text_format=AIAnalysis,
        )
        if not response.output_parsed:
            raise AIUnavailable("The model returned no structured analysis")
        return response.output_parsed

    def cover_letter(self, name: str, job_description: str, brief: dict, ledger: dict[str, str]) -> AICoverLetter:
        response = self.client.responses.parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": "Write the BODY paragraphs only of a concise professional cover letter. The letter template supplies its own salutation (e.g. 'Dear Hiring Manager,') and its own closing/signature line - do not write a salutation, a closing ('Regards', 'Sincerely', 'Best', etc.), or the applicant's name anywhere in your paragraphs; start directly with the first substantive sentence and end after the last substantive sentence. Use only facts in the evidence ledger. Each factual paragraph must cite the evidence IDs that support it. Do not claim unsupported requirements, qualifications, outcomes, or metrics."},
                {"role": "user", "content": f"APPLICANT: {name}\nJOB DESCRIPTION:\n{job_description}\nAPPROVED BRIEF:\n{brief}\nEVIDENCE LEDGER:\n{ledger}\n\nProvide three to four letter paragraphs; citations are provided separately as parallel paragraph_evidence."},
            ],
            text_format=AICoverLetter,
        )
        if not response.output_parsed:
            raise AIUnavailable("The model returned no structured cover letter")
        return response.output_parsed
