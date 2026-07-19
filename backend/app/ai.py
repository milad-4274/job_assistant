"""OpenAI integration. The key remains server-side and is never returned by an API route."""
from openai import BadRequestError, OpenAI
from .core import settings
from .domain import AIAnalysis, AICoverLetter

class AIUnavailable(RuntimeError): pass

class TailoringAI:
    # Some models (reasoning models in particular) reject `temperature` entirely; once that's
    # observed, stop sending it for the rest of the process instead of eating a failed call every time.
    _temperature_supported = True

    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise AIUnavailable("OPENAI_API_KEY is not configured")
        self.client = OpenAI(api_key=settings.openai_api_key)

    def _parse(self, **kwargs):
        """Wraps responses.parse, requesting the lowest temperature the model will accept so the
        same input reliably produces the same requirement classifications and match score."""
        if TailoringAI._temperature_supported:
            try:
                return self.client.responses.parse(temperature=0, **kwargs)
            except BadRequestError as error:
                if "temperature" not in str(error).lower(): raise
                TailoringAI._temperature_supported = False
        return self.client.responses.parse(**kwargs)

    def analysis(self, resume: str, job_description: str, ledger: dict[str, str], notes: str = "", resume_type: str = "fulltime", language: str = "en", availability: str | None = None, strict_language: bool = False, retry_hint: str = "") -> AIAnalysis:
        type_instruction = (
            f"This is a WORKING-STUDENT (Werkstudent) application: the candidate is an active student seeking a part-time working-student role, not a graduate seeking full-time employment. You MUST include exactly one kind=\"summary\" change (never omit it) that explicitly says the candidate is currently studying and is looking for a working-student position"
            + (f", mentioning their stated availability ({availability})" if availability else "")
            + ". Weigh requirements generously - do not penalize the candidate for lacking full-time-only qualifications like many years of continuous professional tenure."
            if resume_type == "workstudent" else
            "This is a full-time application. The summary should focus on professional experience and impact; do not mention ongoing studies or availability constraints unless a requirement directly calls for it."
        )
        if language != "en" and resume_type != "workstudent":
            type_instruction += " You MUST include exactly one kind=\"summary\" change (never omit it, even if only to translate it)."
        language_instruction = (
            "Write EVERY piece of output text - every requirement's `text`, every proposed change's `after` text, and every skill category name you add or rename - entirely in professional business German (Hochdeutsch), even though the evidence ledger and job description may be in English. Do not mix languages within a sentence or across sentences: no stray English words, connectors, or phrasing. The only exception is proper nouns and technology/product names that have no natural German equivalent (e.g. 'Python', 'Kubernetes', a company or university name) - keep those verbatim, but every surrounding word must still be German (e.g. translate 'Data Structures & Algorithms' to 'Datenstrukturen & Algorithmen', and 'English (Professional / IELTS 7.5)' to 'Englisch (Verhandlungssicher / IELTS 7.5)', while leaving 'Python' or 'Kubernetes' untouched). You are translating/rephrasing the underlying facts, never inventing new ones; evidence IDs themselves (e.g. SUM, K3, X2B1) stay unchanged.\n\nCRITICAL - FULL TRANSLATION COVERAGE: the candidate's evidence pool is in English but the output resume must be entirely German, with no leftover English sentences or category labels anywhere. (1) Every single bullet that belongs to an experience you are keeping (include=true in experience_order) MUST get its own kind=\"bullet\" change with that bullet's exact existing id, containing a full German translation of that bullet - even bullets that need no tailoring beyond translation; cite the bullet's own id as its evidence_ids. (2) Every existing skill category listed in the candidate's pool MUST get its own kind=\"skill_category\" change: set `before` to that category's exact existing name, `category` to its German name, and `after` to a comma-separated list translating every item in that category (proper nouns/technology names unchanged, descriptive phrases translated), citing that category's K-ids as evidence_ids - even categories that need no other change beyond translation. Do not skip any bullet or category just because it doesn't need substantive tailoring; anything left in English is a failure."
            if language == "de" else
            "Write EVERY piece of output text entirely in English. Do not mix in German words, connectors, or phrasing."
        )
        if strict_language:
            target_language = "German" if language == "de" else "English"
            translation_checklist = ", that every included bullet id has a matching translated kind=\"bullet\" change, and that every existing skill category has a matching kind=\"skill_category\" translation" if language == "de" else ""
            language_instruction += f" STRICT MODE: a previous attempt at this same request produced text that was not fully in {target_language}, or omitted required changes. Before responding, re-read every requirement and every change you are about to output, sentence by sentence, and rewrite anything that is not fully in the required language. Double-check that a kind=\"summary\" change is present{translation_checklist}."
        if retry_hint:
            language_instruction += f" SPECIFICALLY MISSING LAST TIME: {retry_hint}. Make sure your response covers all of these."
        response = self._parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": "You are a truthful job-application analyst tailoring a candidate's resume for one job. Return only the requested structured data. Never infer missing skills, employers, dates, metrics, responsibilities, or achievements beyond the evidence ledger. The evidence ledger holds a summary line (SUM), skill entries (K-ids), resume bullets (X<experience>B<bullet> ids), and candidate-confirmed notes (N-ids); all are equally valid evidence to cite. Every supported/partially-supported requirement and every proposed change must cite one or more exact evidence IDs.\n\nCLASSIFICATION RUBRIC - apply these definitions literally and consistently; the same input must always yield the same output. `importance`: \"must\" only for explicit gating language (\"required\", \"must have\", \"X+ years required\", a stated degree/certification/eligibility bar); \"preferred\" only when the posting explicitly marks it optional (\"nice to have\", \"a plus\", \"preferred\", \"bonus\"); \"responsibility\" for a day-to-day duty/task the role performs that is not phrased as a qualification gate; \"terminology\" for a tool/technology/keyword mentioned without being framed as either a gate or a duty (e.g. a bare tech-stack listing). `classification`: \"supported\" only when the ledger shows the candidate directly did or has this exact thing; \"partially_supported\" when the ledger shows closely related but not identical evidence (a comparable but different tool, or a lower quantity/duration than asked); \"not_supported\" when the ledger's general domain is present but this specific requirement has no matching or adjacent evidence; \"not_in_source\" when nothing in the ledger relates to this requirement's domain at all. When evidence is genuinely ambiguous between two adjacent levels of either field, always pick the stricter (lower) one - never round up.\n\nThe candidate has more experience entries than any single resume needs. Use experience_order to choose which experience ids to include (include=false to omit ones that don't help this application) - the app always displays included experiences in reverse-chronological order itself, so do not try to reorder them; entries you don't mention stay included.\n\nFor changes: kind=\"summary\" rewrites the summary (evidence_ids should include SUM). kind=\"skill\" adds one evidence-backed skill not already listed; set category to an existing skill category name to file it there, or a new short category name to create one. kind=\"skill_category\" relabels/translates an entire existing category in place: `before`=its exact current name, `category`=its new name (or omit to keep the name), `after`=a comma-separated replacement for its full item list. kind=\"bullet\" either tightens/reorders an existing bullet - set id to that bullet's exact X..B.. id - or contributes a wholly new bullet backed by a candidate note or another true fact; for a new bullet, use a fresh id (e.g. NEWB1) and set category to the experience id (e.g. X2) it belongs under. Do not invent claims beyond the ledger. Keep a summary change within 40% of its source words.\n\nAlso populate job_facts by reading the job description text alone: company_name, company_city (the company's own registered/HQ city, used for the letter's address block), company_address, job_title (this specific position's title/role exactly as stated in the posting, e.g. \"Machine Learning Engineer\" or \"Werkstudent Softwareentwicklung\" - do not paraphrase or translate it), job_city (the city where THIS specific position is based, as stated in the posting - e.g. an office or branch location; this can differ from company_city for a multi-site employer; write \"Remote\" only if the posting explicitly states the role is remote with no city given), recipient_first_name, recipient_last_name, recipient_title. Leave any field \"\" if the posting doesn't state it - never guess a name, title, city, or address that isn't explicitly written there.\n\n" + type_instruction + "\n\n" + language_instruction},
                {"role": "user", "content": f"JOB DESCRIPTION:\n{job_description}\n\nCANDIDATE'S EXPERIENCE POOL (structured; ids in brackets):\n{resume}\n\nCANDIDATE NOTES (additional truthful context not yet reflected as a bullet):\n{notes or '(none provided)'}\n\nEVIDENCE LEDGER (the only allowable evidence citations):\n{ledger}\n\nExtract the most material requirements, classify evidence coverage, choose which experience entries belong via experience_order, propose only evidence-backed changes, and extract job_facts from the job description."},
            ],
            text_format=AIAnalysis,
        )
        if not response.output_parsed:
            raise AIUnavailable("The model returned no structured analysis")
        return response.output_parsed

    def cover_letter(self, name: str, job_description: str, brief: dict, ledger: dict[str, str], resume_type: str = "fulltime", language: str = "en", availability: str | None = None, strict_language: bool = False) -> AICoverLetter:
        type_instruction = (
            "This is a working-student (Werkstudent) application - the candidate is an active student seeking a part-time working-student role. Make that clear early in the letter"
            + (f", including their stated availability ({availability})" if availability else "")
            + "."
            if resume_type == "workstudent" else
            "This is a full-time application."
        )
        language_instruction = (
            "Write the ENTIRE letter body in professional business German (Hochdeutsch). Do not mix in English sentences, phrases, or connectors anywhere. The only exception is proper nouns and technology/product names with no natural German equivalent."
            if language == "de" else
            "Write the ENTIRE letter body in English. Do not mix in German sentences, phrases, or connectors anywhere."
        )
        if strict_language:
            language_instruction += f" STRICT MODE: a previous attempt produced text that was not fully in {'German' if language=='de' else 'English'}. Re-read every paragraph, sentence by sentence, and rewrite anything not fully in the required language before responding."
        response = self._parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": "Write the BODY paragraphs only of a concise professional cover letter. The letter template supplies its own salutation (e.g. 'Dear Hiring Manager,') and its own closing/signature line - do not write a salutation, a closing ('Regards', 'Sincerely', 'Best', etc.), or the applicant's name anywhere in your paragraphs; start directly with the first substantive sentence and end after the last substantive sentence. Use only facts in the evidence ledger. Each factual paragraph must cite the evidence IDs that support it. Do not claim unsupported requirements, qualifications, outcomes, or metrics.\n\n" + type_instruction + " " + language_instruction},
                {"role": "user", "content": f"APPLICANT: {name}\nJOB DESCRIPTION:\n{job_description}\nAPPROVED BRIEF:\n{brief}\nEVIDENCE LEDGER:\n{ledger}\n\nProvide three to four letter paragraphs; citations are provided separately as parallel paragraph_evidence."},
            ],
            text_format=AICoverLetter,
        )
        if not response.output_parsed:
            raise AIUnavailable("The model returned no structured cover letter")
        return response.output_parsed
