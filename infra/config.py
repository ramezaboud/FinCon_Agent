"""application setting loaded from .env and environment variables"""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, settingsConfigDict


# Project root directory (one level up from this file)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Central configuration for Groq cload, LangSmith and Guardrails"""

    model_config = settingsConfigDict(
        env_file = PROJECT_ROOT / ".env",
        env_file_encoding = "utf-8",
        extra = "ignore"
    )

    # Groq Cloud LLM
    groq_api_key: str = ""
    groq_model: str = "groq-llm-13b-v1.0.0"
    groq_temperature: float = 0.0
    groq_max_retries: int = 3

    #LangSmith Observability
    langsmith_api_key: str = ""
    langsmith_tracing: bool = True
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_project: str = "FinCouncil Agent"

    # Guardrails & Runtime
    max_agent_steps: int = 12
    app_env: str = "local"
    policies_path: Path = PROJECT_ROOT / "data" / "policies.json"
    sample_cases_path: Path = PROJECT_ROOT / "data" / "sample_cases.json"


@lru_cache()
def get_settings() -> Settings:
    """Return a cached instance of the Settings class."""
    
    return Settings()