from typing import Literal
from pydantic import BaseModel


class EditSuggestion(BaseModel):
    span_id: str
    original: str
    proposed: str
    rationale: str
    evidence_span_ids: list[str] = []
    status: Literal["supported", "unsupported"] = "supported"


class TailorSuggestions(BaseModel):
    suggestions: list[EditSuggestion]


class ClaimVerdict(BaseModel):
    claim_text: str = ""
    verdict: Literal["verified", "inferred", "unsupported"]
    evidence_span_id: str | None = None
    confidence: float = 1.0


class CriticReport(BaseModel):
    verdicts: list[ClaimVerdict]
    unsupported_count: int
    retry_count: int = 0


class InterviewQuestion(BaseModel):
    question: str
    bucket: Literal["likely", "gap", "company"]
    context: str = ""
    star_prompt: str = ""


class InterviewPrep(BaseModel):
    questions: list[InterviewQuestion]


class CoverLetterVariant(BaseModel):
    tone: Literal["confident", "collaborative", "concise"]
    text: str
    evidence_citations: list[str] = []


class CoverLetterDrafts(BaseModel):
    variants: list[CoverLetterVariant]


class OutreachDrafts(BaseModel):
    recruiter_email: str
    linkedin_dm: str


class LearningResource(BaseModel):
    requirement: str
    resource_name: str
    resource_url: str = ""
    time_estimate: str
    project_idea: str = ""
    is_quick_win: bool = False


class LearningPath(BaseModel):
    resources: list[LearningResource]
