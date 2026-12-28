"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings for AgentProof."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    database_url: str = "sqlite+aiosqlite:///./agentproof.db"

    llm_provider: Literal["ollama", "openai", "gemini", "deterministic"] = "ollama"
    llm_model: str = "qwen2.5vl:3b"
    llm_base_url: str = "http://127.0.0.1:11434"
    llm_api_key: str = ""
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2

    agentproof_master_secret: str = ""
    agentproof_admin_token: str = "dev-admin-token-change-me"

    fixtures_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[2] / "fixtures"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
