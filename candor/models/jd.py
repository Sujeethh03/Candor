from typing import Literal
from pydantic import BaseModel


class JDRequirement(BaseModel):
    id: str
    text: str
    type: Literal["skill", "experience", "credential"]
    priority: Literal["must-have", "nice-to-have"]


class ParsedJD(BaseModel):
    requirements: list[JDRequirement]
    company: str
    role_title: str
    raw_text: str = ""
