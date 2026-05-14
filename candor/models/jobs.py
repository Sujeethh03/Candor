from pydantic import BaseModel


class JobSearchResult(BaseModel):
    title: str
    company: str
    location: str = ""
    jd_snippet: str = ""
    url: str = ""
    source: str = ""


class ScoredJob(BaseModel):
    job: JobSearchResult | None = None
    fit_score: int = 0  # 0–100
    top_matches: list[str] = []
    top_gaps: list[str] = []


class RankedJobList(BaseModel):
    jobs: list[ScoredJob]
