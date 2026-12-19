from functools import lru_cache
from typing import List, Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MSME Negotiator AI"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # PostgreSQL primary transactional database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/msme_negotiator"

    # Hindsight configuration (independent of LLM provider choice)
    hindsight_base_url: str = "http://localhost:8888"
    hindsight_api_key: str = ""
    hindsight_timeout_seconds: float = 30.0

    # Groq is the configured negotiation provider; fallback remains opt-in.
    llm_provider: Literal["gemini", "openrouter", "groq"] = "groq"
    llm_allow_fallback: bool = False
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    llm_temperature: float = 0.25

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemini-2.5-flash"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = ""
    groq_temperature: float = 0.25
    groq_timeout_seconds: float = 30.0
    groq_max_retries: int = 2

    # Business separation / security
    workspace_auth_secret: str = "msme-negotiator-dev-secret"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def database_engine_name(self) -> str:
        if self.database_url.startswith("postgresql"):
            return "PostgreSQL"
        if self.database_url.startswith("sqlite"):
            return "SQLite (test-only)"
        return self.database_url.split("://")[0]

    @property
    def active_llm_model(self) -> str:
        if self.llm_provider == "gemini":
            return self.gemini_model
        if self.llm_provider == "openrouter":
            return self.openrouter_model
        return self.groq_model

    @property
    def hindsight_configured(self) -> bool:
        if not self.hindsight_base_url.strip():
            return False
        if "api.hindsight.ai" in self.hindsight_base_url and not self.hindsight_api_key.strip():
            return False
        return True

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key and self.groq_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
