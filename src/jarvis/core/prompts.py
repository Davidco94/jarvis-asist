"""Versioned prompt loader. See SPEC US-X.6.

Prompts live at `<repo_root>/prompts/<name>.md`. The active version is chosen by
the `ACTIVE_SYSTEM_PROMPT` env var (default `system_v1`) — rollback is a config
swap, not a code change.

`render()` substitutes `{{CURRENT_DATETIME}}` with the operator's current local
time on each call. Other placeholders are accepted via kwargs.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import jarvis
from jarvis.core.datetime import format_for_prompt
from jarvis.core.settings import get_settings


@lru_cache(maxsize=1)
def _prompts_root() -> Path:
    """Resolve `<repo>/prompts/` from the jarvis package location.

    `jarvis.__file__` → `<repo>/src/jarvis/__init__.py`; parents[2] is the repo root.
    """
    package_init = Path(jarvis.__file__).resolve()
    return package_init.parents[2] / "prompts"


def load(name: str | None = None) -> str:
    """Read a prompt file by stem (without `.md`). Default = active system prompt."""
    stem = name or get_settings().active_system_prompt
    path = _prompts_root() / f"{stem}.md"
    if not path.is_file():
        raise FileNotFoundError(f"prompt {stem!r} not found at {path}")
    return path.read_text(encoding="utf-8")


def render(name: str | None = None, **substitutions: str) -> str:
    """Load a prompt and substitute `{{KEY}}` placeholders.

    `{{CURRENT_DATETIME}}` is auto-filled with the operator's current local time;
    pass extra `KEY=value` kwargs for additional placeholders.
    """
    text = load(name)
    auto = {"CURRENT_DATETIME": format_for_prompt()}
    for key, value in (auto | substitutions).items():
        text = text.replace(f"{{{{{key}}}}}", value)
    return text
