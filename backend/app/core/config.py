from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    APP_NAME: str = "SmartWork AI"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    # Security
    SECRET_KEY: str = Field(default="change-me-to-a-long-random-secret")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS: comma-separated in env, parsed to list
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    # Database / infrastructure
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://smartwork:smartwork@localhost:5433/smartwork"
    )
    REDIS_URL: str = Field(default="redis://localhost:6380/0")

    # AI provider abstraction
    LLM_PROVIDER: str = "ollama"
    LLM_MODEL: str = "mistral"
    OLLAMA_HOST: str = "http://localhost:11434"
    EMBEDDING_PROVIDER: str = "ollama"
    EMBEDDING_MODEL: str = "nomic-embed-text"
    EMBEDDING_DIM: int = 768

    # Storage
    STORAGE_DIR: str = "./storage"
    MAX_UPLOAD_SIZE_MB: int = 50

    # Documents
    # "inline" processes uploads in the request; "celery" offloads to the worker.
    DOCUMENT_PROCESSING_MODE: str = "inline"
    EMBEDDINGS_ENABLED: bool = True
    CHUNK_MAX_CHARS: int = 1200
    CHUNK_OVERLAP_CHARS: int = 120

    # LinkedIn OAuth (CV import)
    LINKEDIN_CLIENT_ID: str = ""
    LINKEDIN_CLIENT_SECRET: str = ""
    LINKEDIN_REDIRECT_URI: str = "http://localhost:3000/cv/linkedin/callback"

    # Connectors
    HTTP_CONNECTOR_TIMEOUT: int = 30
    # Outbound HTTP safety (SSRF protection). Hosts explicitly listed here bypass the
    # private-network block; enable PRIVATE_HOSTS only for trusted local setups.
    CONNECTOR_ALLOWED_HOSTS: Annotated[list[str], NoDecode] = Field(default_factory=list)
    CONNECTOR_ALLOW_PRIVATE_HOSTS: bool = False

    # Billing / paiement
    BILLING_PROVIDER: str = "mock"
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PRICE_FREE: str = ""
    STRIPE_PRICE_PREMIUM: str = ""
    STRIPE_PRICE_BUSINESS: str = ""

    # Assistant / RAG
    RAG_TOP_K: int = 6
    RAG_MIN_RESULTS: int = 1
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_TOKENS: int = 800
    AI_COST_PER_1K_PROMPT: float = 0.0
    AI_COST_PER_1K_COMPLETION: float = 0.0
    DELIVERABLE_MAX_SOURCES: int = 10
    DELIVERABLE_MAX_EXCERPTS: int = 8
    DELIVERABLE_MAX_TABLE_ROWS: int = 5000

    # Dashboards / KPI
    DASHBOARD_MAX_ROWS: int = 20000
    DASHBOARD_MAX_PREVIEW_ROWS: int = 20
    DASHBOARD_MAX_DATASETS: int = 10
    DASHBOARD_MAX_KPIS: int = 50
    DASHBOARD_MAX_SERIES: int = 12

    # Reports
    REPORT_MAX_SOURCES: int = 20
    REPORT_HISTORY_LIMIT: int = 50
    REPORT_FRESHNESS_DAYS_DAILY: int = 2
    REPORT_FRESHNESS_DAYS_WEEKLY: int = 8
    REPORT_FRESHNESS_DAYS_MONTHLY: int = 32
    ABSTAIN_MESSAGE: str = (
        "Je n'ai pas trouvé d'information suffisante dans vos documents pour répondre "
        "de manière fiable. Précisez votre question ou importez le document concerné."
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_cors(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("CONNECTOR_ALLOWED_HOSTS", mode="before")
    @classmethod
    def _split_allowed_hosts(cls, value: object) -> object:
        if isinstance(value, str):
            return [host.strip() for host in value.split(",") if host.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    @property
    def storage_path(self) -> Path:
        return Path(self.STORAGE_DIR)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
