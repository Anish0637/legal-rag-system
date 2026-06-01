"""Application settings and configuration."""
import logging
import sys
from pathlib import Path
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings
from pydantic_settings import SettingsConfigDict
import structlog


LEGACY_OPENAI_MODEL_ALIASES = {
    "gpt-4-turbo-preview": "gpt-4o-mini",
}


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # Application
    APP_NAME: str = "Legal RAG System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # OpenAI
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o-mini"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    TEMPERATURE: float = 0.7

    # Vector Store - Pinecone Configuration
    PINECONE_API_KEY: str
    PINECONE_INDEX_NAME: str = "legal-documents"
    PINECONE_METRIC: str = "cosine"
    PINECONE_CLOUD: str = "aws"
    PINECONE_REGION: str = "us-east-1"
    EMBEDDING_DIMENSION: int = 1536  # OpenAI embedding dimension
    ENABLE_HYBRID_SEARCH: bool = True
    HYBRID_LEXICAL_WEIGHT: float = 0.35
    HYBRID_CANDIDATE_MULTIPLIER: int = 4
    ENABLE_PINECONE_NATIVE_HYBRID: bool = False
    SPARSE_VOCAB_SIZE: int = 50000
    SPARSE_MAX_TERMS: int = 80

    # Document Storage
    DOCUMENT_STORAGE_PATH: Path = Path("./data/documents")

    # Guardrails
    ENABLE_GUARDRAILS: bool = True
    GUARDRAIL_CONFIDENCE_THRESHOLD: float = 0.8
    MAX_DOCUMENT_LENGTH: int = 50000

    # Routing
    ENABLE_ROUTING: bool = True
    ROUTING_CONFIDENCE_THRESHOLD: float = 0.7

    # LLM Chain
    MAX_RETRIES: int = 3
    RETRY_DELAY: float = 1.0
    REQUEST_TIMEOUT: int = 30

    # Logging
    LOG_FORMAT: str = "json"

    # Observability
    ENABLE_METRICS: bool = True
    METRICS_PATH: str = "/metrics"
    ENABLE_TRACING: bool = True
    OTEL_SERVICE_NAME: str = "legal-rag-system"
    OTEL_EXPORTER_OTLP_ENDPOINT: str | None = None
    OTEL_CONSOLE_EXPORT: bool = False

    # Conversation Memory
    ENABLE_MEMORY: bool = False
    POSTGRES_DSN: str = "postgresql://legalrag:legalrag@postgres:5432/legalrag"
    REDIS_URL: str = "redis://redis:6379/0"
    SESSION_TTL_SECONDS: int = 86400
    SESSION_HISTORY_LIMIT: int = 12
    SUMMARY_WINDOW_MESSAGES: int = 10

    @field_validator("*", mode="before")
    @classmethod
    def _sanitize_env_strings(cls, value: Any) -> Any:
        """Normalize string values loaded from env files (handles CRLF and extra quotes)."""
        if isinstance(value, str):
            normalized = value.strip().strip('"').strip("'")
            return LEGACY_OPENAI_MODEL_ALIASES.get(normalized, normalized)
        return value


# Global settings instance
settings = Settings()


_logging_configured = False


def configure_logging() -> None:
    """Configure application logging once."""
    global _logging_configured
    if _logging_configured:
        return

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]

    if settings.LOG_FORMAT.lower() == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
        force=True,
    )

    structlog.configure(
        processors=shared_processors
        + [
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _logging_configured = True


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get configured logger instance."""
    configure_logging()
    return structlog.get_logger(name).bind(component=name)
