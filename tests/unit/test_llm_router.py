"""LLMRouter — Slice 1 covers routing decisions only (no real SDK calls).

Routing rules under test:
  • Hebrew → always Gemini.
  • Trivial English → Groq.
  • Default English → Gemini.
  • complexity_hint='high' → NotImplementedError (reserved future lane).
"""

from __future__ import annotations

import pytest

from jarvis.agents.llm_router import (
    LLMRouter,
    Provider,
    detect_language,
    route,
)

# ── language detection ────────────────────────────────────────────────────


def test_detect_language_pure_english() -> None:
    assert detect_language("What's on my calendar today?") == "en"


def test_detect_language_pure_hebrew() -> None:
    assert detect_language("מה יש לי ביומן היום?") == "he"


def test_detect_language_mixed_treated_as_hebrew() -> None:
    """When uncertain, route to Gemini. Mixed = Hebrew."""
    assert detect_language("schedule תור at 5pm next Tuesday") == "he"


def test_detect_language_empty_is_english_default() -> None:
    assert detect_language("") == "en"


# ── routing decisions ─────────────────────────────────────────────────────


def test_default_english_routes_to_gemini(settings_env: object) -> None:
    decision = route("What's on my calendar today?")
    assert decision.provider is Provider.GEMINI
    assert decision.model == "gemini-2.5-flash"
    assert decision.reason == "default-gemini"


def test_hebrew_routes_to_gemini_even_when_trivial(settings_env: object) -> None:
    """Hebrew is pinned to Gemini regardless of complexity hint."""
    decision = route("מה יש לי ביומן?", complexity_hint="trivial")
    assert decision.provider is Provider.GEMINI
    assert decision.reason == "hebrew-pinned-to-gemini"


def test_trivial_english_routes_to_groq(settings_env: object) -> None:
    decision = route("classify this message", complexity_hint="trivial")
    assert decision.provider is Provider.GROQ
    assert decision.model == "llama-3.3-70b-versatile"
    assert decision.reason == "trivial-english-routed-to-groq"


def test_default_hebrew_routes_to_gemini(settings_env: object) -> None:
    decision = route("תקבע לי תור לרופא שיניים")
    assert decision.provider is Provider.GEMINI
    assert decision.reason == "hebrew-pinned-to-gemini"


def test_high_complexity_raises_not_implemented(settings_env: object) -> None:
    with pytest.raises(NotImplementedError, match="paid escalation"):
        route("any text", complexity_hint="high")


# ── LLMRouter class ───────────────────────────────────────────────────────


def test_llm_router_decide_delegates_to_route(settings_env: object) -> None:
    router = LLMRouter()
    decision = router.decide("שלום")
    assert decision.provider is Provider.GEMINI


async def test_llm_router_call_not_implemented_in_slice_1(settings_env: object) -> None:
    router = LLMRouter()
    with pytest.raises(NotImplementedError, match="Slice 2"):
        await router.call(messages=[{"role": "user", "content": "hello"}])
