"""
Central configuration. Reads settings from environment variables and the .env file,
so the rest of the code never hard-codes a URL or a secret key.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    serpapi_key: str = ""
    gemini_api_key: str = ""
    groq_api_key: str = ""
    redis_url: str = "redis://localhost:6379"
    qdrant_url: str = "http://localhost:6333"
    log_level: str = "INFO"
    max_agent_iterations: int = 2
    scholar_scraping_enabled: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()