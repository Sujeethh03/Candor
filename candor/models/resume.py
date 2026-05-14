from pydantic import BaseModel


class ResumeSpan(BaseModel):
    id: str  # e.g. "work_0_bullet_2"
    section: str  # "work" | "education" | "skills" | "summary" | "contact"
    text: str
    metadata: dict = {}


class ParsedResume(BaseModel):
    spans: list[ResumeSpan]
    contact: dict = {}
    raw_text: str = ""
