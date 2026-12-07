"""Centralized application settings loaded strictly from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Typed configuration for the RAG backend service.

    All secrets must come from environment variables or a local `.env` file.
    """

    model_config = SettingsConfigDict(
        env_file=(_ROOT_ENV, ".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Prefer explicit `.env` over stale local OS env vars, while Render uses OS env vars."""
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)

    # Application & CORS
    app_name: str = "Zero-Cost Production RAG Service"
    app_env: str = "development"
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Authentication (Argon2 + JWT)
    jwt_secret_key: str = "dev-insecure-change-in-production-at-least-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # Primary LLM + Prompt Guard (GroqCloud)
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    prompt_guard_model: str = "meta-llama/llama-prompt-guard-2-86m"

    # Embeddings + Failover LLM (Google Gemini)
    gemini_api_key: str = ""
    gemini_embed_model: str = "gemini-embedding-001"
    embed_dimensions: int = 768
    gemini_failover_model: str = "gemini-2.5-flash"
    gemini_openai_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"

    # Optional Local Private Mode (Ollama)
    use_ollama: bool = False
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "llama3.1:8b"

    # Vector Database (Qdrant Cloud Free)
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "rag_chunks"

    # Relational Database (Neon Postgres Free)
    database_url: str = ""

    # Observability (Langfuse Cloud Free - optional)
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Agentic Web Search (Tavily Free Tier)
    tavily_api_key: str = ""
    web_search_max_results: int = 5
    web_search_timeout_seconds: float = 12.0

    # Ingestion & Retrieval Limits
    max_file_size_bytes: int = 15 * 1024 * 1024  # 15 MB
    max_pdf_pages: int = 50
    min_chars_per_pdf_page: int = 50
    max_question_chars: int = 1000
    chunk_size_tokens: int = 512
    chunk_overlap_ratio: float = 0.15
    top_k: int = 5
    similarity_threshold: float = 0.35
    allowed_extensions: tuple[str, ...] = (".pdf", ".docx", ".pptx", ".md", ".txt")

    # External I/O Resilience
    external_timeout_seconds: float = 20.0
    max_retries: int = 2
    embed_batch_size: int = 25

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
