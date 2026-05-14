from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

MODELS: dict[str, str] = {
    "parser": "gpt-4o-mini",
    "ats_scanner": "gpt-4o-mini",
    "fit_prescreener": "gpt-4o-mini",
    "gap_analyst": "gpt-4o-mini",
    "web_researcher": "gpt-4o-mini",
    "interview_coach": "gpt-4o-mini",
    "cover_letter": "gpt-4o-mini",
    "outreach_drafter": "gpt-4o-mini",
    "skills_gap_advisor": "gpt-4o-mini",
    "tailor": "gpt-4o",
    "critic": "gpt-4o",
}


def get_model(agent: str, preset: str = "default") -> str:
    return MODELS.get(agent, "gpt-4o-mini")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    openai_api_key: str = Field(default="")
    tavily_api_key: str = Field(default="")
    adzuna_app_id: str = Field(default="")
    adzuna_api_key: str = Field(default="")
    web_cache_ttl_hours: int = Field(default=24)
    max_critic_retries: int = Field(default=2)
    db_url: str = Field(default="sqlite:///candor.db")


settings = Settings()
