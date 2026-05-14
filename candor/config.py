from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

LOCAL_MODEL = "llama3.1:8b"

HYBRID_MODELS: dict[str, str] = {
    "parser": LOCAL_MODEL,
    "ats_scanner": LOCAL_MODEL,
    "fit_prescreener": LOCAL_MODEL,
    "gap_analyst": "gpt-4o-mini",
    "web_researcher": "gpt-4o-mini",
    "interview_coach": "gpt-4o-mini",
    "cover_letter": "gpt-4o-mini",
    "outreach_drafter": "gpt-4o-mini",
    "skills_gap_advisor": "gpt-4o-mini",
    "tailor": "gpt-4o",
    "critic": "gpt-4o",
}

LOCAL_ONLY_MODELS: dict[str, str] = {k: LOCAL_MODEL for k in HYBRID_MODELS}

PRESET_MODELS = {
    "hybrid": HYBRID_MODELS,
    "local-only": LOCAL_ONLY_MODELS,
}


def get_model(agent: str, preset: str = "hybrid") -> str:
    return PRESET_MODELS.get(preset, HYBRID_MODELS).get(agent, "gpt-4o-mini")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    openai_api_key: str = Field(default="")
    tavily_api_key: str = Field(default="")
    adzuna_app_id: str = Field(default="")
    adzuna_api_key: str = Field(default="")
    ollama_host: str = Field(default="http://localhost:11434")
    default_preset: str = Field(default="hybrid")
    web_cache_ttl_hours: int = Field(default=24)
    max_critic_retries: int = Field(default=2)
    db_url: str = Field(default="sqlite:///candor.db")


settings = Settings()
