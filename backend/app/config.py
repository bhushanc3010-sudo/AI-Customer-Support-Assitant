"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized settings for FastAPI, Neon PostgreSQL, Gemini AI, and RAG."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "AI-Powered Customer Support Assistant"
    app_env: str = "development"
    api_prefix: str = "/api/v1"

    # Google Gemini API
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 768

    # Database (Neon PostgreSQL + pgvector)
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/ai_support_db?sslmode=require"
    test_database_url: str = ""

    # JWT Authentication
    jwt_secret_key: str = "dev-only-change-in-production-secret-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # RAG & Chatbot Tuning
    chunk_size: int = 800
    chunk_overlap: int = 120
    similarity_threshold: float = 0.45
    max_context_messages: int = 10
    max_upload_size_mb: int = 10

    # Rate Limiting (requests per minute per IP)
    rate_limit_per_minute: int = 60


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
