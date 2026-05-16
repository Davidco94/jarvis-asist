"""Tool registry — plugin pattern, decorator-driven. See SPEC US-1.4.

Architectural rules:
  • Tools self-register on import. No central dispatcher.
  • Mutating tools set `requires_confirmation = True` AND wire idempotency (US-X.7, Slice 4).
  • The registry is provider-agnostic; `list_for_llm()` emits an OpenAI/Gemini-shaped
    schema. The provider adapter in `agents/llm_router.py` shims for other providers
    (Anthropic uses `input_schema` instead of `parameters`).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar


class BaseTool(ABC):
    """Subclass + register via @register() to expose a capability to the LLM agent."""

    name: ClassVar[str]
    description: ClassVar[str]
    parameters_schema: ClassVar[dict[str, Any]]
    requires_confirmation: ClassVar[bool] = False
    category: ClassVar[str] = "general"

    @abstractmethod
    async def run(self, **kwargs: Any) -> Any:
        """Execute the tool. Return a JSON-serializable value the agent can summarize."""


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Registry record. Carries metadata + the instantiated tool."""

    name: str
    description: str
    parameters_schema: dict[str, Any]
    requires_confirmation: bool
    category: str
    tool: BaseTool


_REGISTRY: dict[str, ToolDefinition] = {}

_REQUIRED_ATTRS = ("name", "description", "parameters_schema")


def register() -> Callable[[type[BaseTool]], type[BaseTool]]:
    """Class decorator. Instantiate the tool and store its definition.

    Usage:
        @register()
        class ListCalendarEvents(BaseTool):
            name = "list_calendar_events"
            description = "..."
            parameters_schema = {"type": "object", "properties": {...}, "required": [...]}
            async def run(self, **kwargs: Any) -> Any: ...
    """

    def decorator(cls: type[BaseTool]) -> type[BaseTool]:
        for attr in _REQUIRED_ATTRS:
            if not getattr(cls, attr, None):
                raise TypeError(f"{cls.__name__} missing required class attribute {attr!r}")
        if cls.name in _REGISTRY:
            raise ValueError(f"tool {cls.name!r} already registered")
        _REGISTRY[cls.name] = ToolDefinition(
            name=cls.name,
            description=cls.description,
            parameters_schema=cls.parameters_schema,
            requires_confirmation=cls.requires_confirmation,
            category=cls.category,
            tool=cls(),
        )
        return cls

    return decorator


def get(name: str) -> ToolDefinition:
    """Look up by name; raises KeyError if not registered."""
    return _REGISTRY[name]


def list_all() -> list[ToolDefinition]:
    """All registered tools, sorted by name."""
    return sorted(_REGISTRY.values(), key=lambda t: t.name)


def list_for_llm() -> list[dict[str, Any]]:
    """Tool definitions in OpenAI/Gemini-compatible function-calling shape.

    Anthropic adapter (when added) maps `parameters` → `input_schema`.
    """
    return [
        {
            "name": t.name,
            "description": t.description,
            "parameters": t.parameters_schema,
        }
        for t in list_all()
    ]


def _clear_for_tests() -> None:
    """Wipe the registry. Test-only — never call from app code."""
    _REGISTRY.clear()
