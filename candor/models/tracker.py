from datetime import datetime, date
from typing import Literal
from pydantic import BaseModel, Field
import uuid


class Application(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    company: str
    role_title: str
    jd_url: str | None = None
    status: Literal["saved", "applied", "phone_screen", "interview", "offer", "closed"] = "saved"
    run_id: str | None = None
    cover_letter_variant: Literal["confident", "collaborative", "concise"] | None = None
    follow_up_date: date | None = None
    notes: str = ""
    status_history: list[dict] = []
