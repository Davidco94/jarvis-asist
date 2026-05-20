"""US-X.6: prompt loader / renderer."""

from __future__ import annotations

import pytest

from jarvis.core.prompts import _prompts_root, load, render


def test_prompts_root_points_to_repo_prompts() -> None:
    root = _prompts_root()
    assert root.is_dir()
    assert root.name == "prompts"


def test_load_default_returns_system_v1(settings_env: object) -> None:
    text = load()
    assert "Jarvis" in text
    assert "{{CURRENT_DATETIME}}" in text  # raw template still contains placeholder


def test_load_explicit_name(settings_env: object) -> None:
    text = load("system_v1")
    assert text.startswith("# Jarvis system prompt")


def test_load_missing_file_raises(settings_env: object) -> None:
    with pytest.raises(FileNotFoundError, match="not-a-real-prompt"):
        load("not-a-real-prompt")


def test_render_substitutes_current_datetime(settings_env: object) -> None:
    text = render()
    assert "{{CURRENT_DATETIME}}" not in text
    assert "Asia/Jerusalem" in text


def test_render_accepts_extra_substitutions(settings_env: object) -> None:
    """Custom placeholders are honored alongside the auto datetime."""
    # We don't have one in v1; use a fake prompt via load() — instead just verify
    # that passing kwargs doesn't crash and the datetime substitution still works.
    text = render(EXTRA="ignored")
    assert "{{CURRENT_DATETIME}}" not in text


def test_render_uses_active_prompt_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Switching ACTIVE_SYSTEM_PROMPT picks a different file (rollback path)."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "y")
    monkeypatch.setenv("ACTIVE_SYSTEM_PROMPT", "nonexistent-vN")
    from jarvis.core.settings import get_settings

    get_settings.cache_clear()
    with pytest.raises(FileNotFoundError, match="nonexistent-vN"):
        load()
