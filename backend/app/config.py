"""Environment-driven settings. No credentials are hardcoded."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./data/app.db"  # use postgresql+psycopg://... in production
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "CHANGE-ME-IN-PRODUCTION"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    cors_origins: str = "http://localhost:5173"
    rate_limit_per_minute: int = 60

    # LLM provider (APIsFreeLLM, OpenAI-compatible). Validated against provider docs 2026-12:
    # base https://api.apisfreellm.com/v1, model free-ai, 32k context, key optional.
    apisfreellm_api_key: str = "free"
    apisfreellm_base_url: str = "https://api.apisfreellm.com/v1"
    apisfreellm_model: str = "free-ai"
    llm_timeout_seconds: float = 90.0
    llm_max_retries: int = 3
    llm_max_context_tokens: int = 32000
    llm_max_output_tokens: int = 1500

    # RAG
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chroma_path: str = "./data/chroma"
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 50
    min_relevance_score: float = 0.45
    retrieval_top_k: int = 20
    context_top_n: int = 6
    context_char_budget: int = 18000
    parent_max_chars: int = 6000   # sections longer than this are not expanded to the whole parent

    tax_config_dir: str = "./app/tax/configs"


@lru_cache
def get_settings() -> Settings:
    return Settings()
