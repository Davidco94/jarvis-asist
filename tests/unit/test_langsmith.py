"""US-1.15: graceful LangSmith tracing configuration."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from jarvis.core.settings import get_settings
from jarvis.integrations.langsmith import configure_tracing

_TRACING_VARS = ("LANGSMITH_TRACING", "LANGSMITH_API_KEY", "LANGSMITH_PROJECT")


@pytest.fixture(autouse=True)
def _restore_langsmith_env() -> Iterator[None]:
    """configure_tracing() mutates os.environ directly; snapshot and restore it."""
    snapshot = {k: os.environ.get(k) for k in _TRACING_VARS}
    yield
    for key, value in snapshot.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


def _base_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "a")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "b")


def test_langsmith_disabled_when_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    _base_env(monkeypatch)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    os.environ.pop("LANGSMITH_TRACING", None)

    assert configure_tracing() is False
    assert "LANGSMITH_TRACING" not in os.environ


def test_langsmith_enabled_when_key_present(monkeypatch: pytest.MonkeyPatch) -> None:
    _base_env(monkeypatch)
    monkeypatch.setenv("LANGSMITH_API_KEY", "ls-secret")
    os.environ.pop("LANGSMITH_TRACING", None)
    os.environ.pop("LANGSMITH_PROJECT", None)

    assert configure_tracing() is True
    assert os.environ["LANGSMITH_TRACING"] == "true"
    assert os.environ["LANGSMITH_API_KEY"] == "ls-secret"
    assert os.environ["LANGSMITH_PROJECT"] == "jarvis"


def test_langsmith_respects_existing_project(monkeypatch: pytest.MonkeyPatch) -> None:
    _base_env(monkeypatch)
    monkeypatch.setenv("LANGSMITH_API_KEY", "ls-secret")
    os.environ["LANGSMITH_PROJECT"] = "custom-project"

    assert configure_tracing() is True
    assert os.environ["LANGSMITH_PROJECT"] == "custom-project"


def test_langsmith_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _base_env(monkeypatch)

    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    get_settings.cache_clear()
    configure_tracing()

    monkeypatch.setenv("LANGSMITH_API_KEY", "ls-secret")
    get_settings.cache_clear()
    configure_tracing()
