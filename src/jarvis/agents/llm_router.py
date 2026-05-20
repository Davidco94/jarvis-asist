"""LLMRouter — provider + model selection. See ARCH ADR-005, SPEC US-1.5.

Phase 1 routing rules:
  • Hebrew text  → always Gemini 2.5 Flash (Groq's Llama 3.3 is not trained on Hebrew).
  • complexity_hint='trivial' + English → Groq Llama 3.3 70B (free, sub-300ms TTFT).
  • Default                              → Gemini 2.5 Flash.
  • complexity_hint='high'               → reserved escalation lane; NotImplementedError
                                           until the paid-swap trigger fires (see
                                           docs/decisions/llm-provider.md).

Slice 1 ships routing logic only. Slice 2 wires google-genai and groq SDKs into `call()`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal

from jarvis.core.settings import Settings, get_settings

ComplexityHint = Literal["trivial", "default", "high"]


class Provider(StrEnum):
    GEMINI = "gemini"
    GROQ = "groq"


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    provider: Provider
    model: str
    reason: str  # short human-readable explanation, surfaced in traces + audit log


# Hebrew Unicode range: U+0590..U+05FF (Hebrew block).
_HEBREW_RANGE = range(0x0590, 0x0600)


def detect_language(text: str) -> Literal["he", "en"]:
    """Return 'he' if the text contains any Hebrew character, else 'en'.

    Mixed-language messages are treated as Hebrew — conservative: when uncertain,
    keep the request on Gemini (which handles both well) rather than Groq
    (which is not officially trained on Hebrew).
    """
    if any(ord(ch) in _HEBREW_RANGE for ch in text):
        return "he"
    return "en"


def route(
    text: str,
    complexity_hint: ComplexityHint = "default",
    settings: Settings | None = None,
) -> RoutingDecision:
    """Pick a provider + model for the given user text and complexity hint."""
    s = settings or get_settings()

    if complexity_hint == "high":
        raise NotImplementedError(
            "complexity_hint='high' is reserved for the future paid escalation lane "
            "(Gemini 2.5 Pro / Claude Sonnet). See docs/decisions/llm-provider.md."
        )

    language = detect_language(text)
    if language == "he":
        return RoutingDecision(
            provider=Provider.GEMINI,
            model=s.gemini_model,
            reason="hebrew-pinned-to-gemini",
        )

    if complexity_hint == "trivial":
        return RoutingDecision(
            provider=Provider.GROQ,
            model=s.groq_model,
            reason="trivial-english-routed-to-groq",
        )

    return RoutingDecision(
        provider=Provider.GEMINI,
        model=s.gemini_model,
        reason="default-gemini",
    )


class LLMRouter:
    """Routes + (Slice 2+) executes LLM calls.

    Slice 1: routing decision only. `call()` raises NotImplementedError.
    Slice 2: wires google-genai + groq SDKs; implements `call()`.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def decide(self, text: str, complexity_hint: ComplexityHint = "default") -> RoutingDecision:
        return route(text, complexity_hint, settings=self._settings)

    async def call(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        complexity_hint: ComplexityHint = "default",
    ) -> Any:
        """Execute an LLM call. Slice 2 wires the real SDKs."""
        raise NotImplementedError("LLMRouter.call lands in Phase 1 Slice 2")
