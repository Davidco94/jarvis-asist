"""Typed application settings, loaded once from env."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration. Missing required values cause startup failure."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Environment ────────────────────────────────────────────────────────
    env: Literal["dev", "prod", "test"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_pii: bool = False
    log_format: Literal["json", "pretty"] = "pretty"

    # ── Telegram ───────────────────────────────────────────────────────────
    telegram_bot_token: SecretStr
    telegram_webhook_secret: SecretStr
    telegram_webhook_url: str | None = None
    allowed_telegram_user_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)

    # ── Redis ──────────────────────────────────────────────────────────────
    redis_url: str = "redis://redis:6379/0"

    # ── Postgres ───────────────────────────────────────────────────────────
    postgres_dsn: str = "postgresql+asyncpg://jarvis:jarvis@postgres:5432/jarvis"

    # ── Celery ─────────────────────────────────────────────────────────────
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None

    # ── HTTP ───────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"  # noqa: S104  — bound inside container, not host network
    api_port: int = 8000

    # ── Time ───────────────────────────────────────────────────────────────
    tz: str = "Asia/Jerusalem"  # IANA name; operator timezone used by datetime helpers + prompt

    # ── LLM providers (Phase 1+) ───────────────────────────────────────────
    # Keys are optional at boot so Phase 0 services keep working without them.
    # Downstream code (slice 2+) raises on first use if the key it needs is None.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-2.5-flash"
    groq_api_key: SecretStr | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    langsmith_api_key: SecretStr | None = None  # absent = no tracing, no error

    # ── Secrets (Phase 1+) ─────────────────────────────────────────────────
    # Fernet symmetric key for OAuth refresh-token encryption at rest (US-1.3).
    # Generate once:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # Loss of this key = unrecoverable OAuth tokens (re-auth recovers the system).
    fernet_key: SecretStr | None = None

    # ── Prompts (Phase 1+, US-X.6) ─────────────────────────────────────────
    active_system_prompt: str = "system_v1"  # filename stem under prompts/; rollback = swap env var

    @field_validator("allowed_telegram_user_ids", mode="before")
    @classmethod
    def _split_csv(cls, v: str | list[int]) -> list[int]:
        """Accept comma-separated env var, e.g. '12345,67890'."""
        if isinstance(v, str):
            return [int(x) for x in v.split(",") if x.strip()]
        return v

    @property
    def broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def is_dev(self) -> bool:
        return self.env == "dev"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once; cached for process lifetime."""
    return Settings()
