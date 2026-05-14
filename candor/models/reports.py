from typing import Literal
from pydantic import BaseModel


class ATSIssue(BaseModel):
    issue: str
    severity: Literal["high", "medium", "low"]
    fix: str


class ATSReport(BaseModel):
    verdict: Literal["pass", "fail"]
    keyword_gaps: list[str] = []
    formatting_issues: list[ATSIssue] = []
    section_issues: list[str] = []


class GapMatch(BaseModel):
    requirement_id: str
    status: Literal["matched", "partial", "missing"]
    evidence_span_ids: list[str] = []
    note: str = ""


class GapReport(BaseModel):
    matches: list[GapMatch]
    alignment_score: int  # 0–100
    score_rationale: str


class CompanyContext(BaseModel):
    company: str = ""
    role_title: str = ""
    news: list[str] = []
    tech_stack: list[str] = []
    culture_signals: list[str] = []
    sources: list[str] = []
