"""US-0.11: pydantic-settings."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from jarvis.core.settings import Settings, get_settings


def test_missing_required_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings()  # type: ignore[call-arg]


def test_user_id_csv_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "y")
    monkeypatch.setenv("ALLOWED_TELEGRAM_USER_IDS", "1, 2,3")
    settings = Settings()  # type: ignore[call-arg]
    assert settings.allowed_telegram_user_ids == [1, 2, 3]


def test_secret_str_not_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "highly-secret")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "also-secret")
    settings = Settings()  # type: ignore[call-arg]
    assert "highly-secret" not in repr(settings)
    assert "also-secret" not in repr(settings)


def test_get_settings_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "a")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "b")
    a = get_settings()
    b = get_settings()
    assert a is b


def test_llm_keys_optional_at_boot(monkeypatch: pytest.MonkeyPatch) -> None:
    """Phase 1 keys are None when absent — services that don't need them still boot."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "a")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "b")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    settings = Settings()  # type: ignore[call-arg]
    assert settings.gemini_api_key is None
    assert settings.groq_api_key is None
    assert settings.langsmith_api_key is None
    assert settings.gemini_model == "gemini-2.5-flash"
    assert settings.groq_model == "llama-3.3-70b-versatile"


def test_llm_keys_loaded_as_secretstr(monkeypatch: pytest.MonkeyPatch) -> None:
    """When present, LLM keys are SecretStr and don't leak in repr."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "a")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "b")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-very-secret-gemini-key")
    monkeypatch.setenv("GROQ_API_KEY", "gsk-very-secret-groq-key")
    monkeypatch.setenv("LANGSMITH_API_KEY", "ls-very-secret-langsmith-key")
    settings = Settings()  # type: ignore[call-arg]
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == "AIza-very-secret-gemini-key"
    assert "AIza-very-secret" not in repr(settings)
    assert "gsk-very-secret" not in repr(settings)
    assert "ls-very-secret" not in repr(settings)


def test_tz_default_is_jerusalem(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "a")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "b")
    settings = Settings()  # type: ignore[call-arg]
    assert settings.tz == "Asia/Jerusalem"


def test_fernet_key_optional_and_not_logged(monkeypatch: pytest.MonkeyPatch) -> None:
    """FERNET_KEY is optional at boot (Slice 1) but doesn't leak in repr when present."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "a")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "b")
    monkeypatch.setenv("FERNET_KEY", "very-secret-fernet-payload")
    settings = Settings()  # type: ignore[call-arg]
    assert settings.fernet_key is not None
    assert settings.fernet_key.get_secret_value() == "very-secret-fernet-payload"
    assert "very-secret-fernet-payload" not in repr(settings)
