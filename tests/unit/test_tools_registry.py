"""US-1.4: Tool registry pattern — register / get / list_for_llm / duplicates."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, ClassVar

import pytest

from jarvis.tools.base import (
    BaseTool,
    _clear_for_tests,
    get,
    list_all,
    list_for_llm,
    register,
)


@pytest.fixture(autouse=True)
def _isolate_registry() -> Iterator[None]:
    _clear_for_tests()
    yield
    _clear_for_tests()


def _sample_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The search query"},
        },
        "required": ["query"],
    }


class _StubSearch(BaseTool):
    name = "stub_search"
    description = "Search for stuff"
    parameters_schema = _sample_schema()

    async def run(self, **kwargs: Any) -> Any:
        return {"query": kwargs["query"], "results": []}


def test_register_and_get_roundtrip() -> None:
    register()(_StubSearch)
    spec = get("stub_search")
    assert spec.name == "stub_search"
    assert spec.description == "Search for stuff"
    assert spec.requires_confirmation is False
    assert spec.category == "general"
    assert isinstance(spec.tool, _StubSearch)


def test_duplicate_registration_raises() -> None:
    register()(_StubSearch)
    with pytest.raises(ValueError, match="already registered"):
        register()(_StubSearch)


def test_missing_attribute_raises_at_register_time() -> None:
    class _Broken(BaseTool):
        # no class attributes set
        async def run(self, **kwargs: Any) -> Any:
            return None

    with pytest.raises(TypeError, match="missing required class attribute"):
        register()(_Broken)


def test_list_for_llm_emits_openai_gemini_shape() -> None:
    register()(_StubSearch)
    defs = list_for_llm()
    assert defs == [
        {
            "name": "stub_search",
            "description": "Search for stuff",
            "parameters": _sample_schema(),
        }
    ]


def test_list_all_sorts_by_name() -> None:
    class _A(BaseTool):
        name = "z_alpha"
        description = "z"
        parameters_schema = _sample_schema()

        async def run(self, **kwargs: Any) -> Any:
            return None

    class _B(BaseTool):
        name = "a_beta"
        description = "a"
        parameters_schema = _sample_schema()

        async def run(self, **kwargs: Any) -> Any:
            return None

    register()(_A)
    register()(_B)
    names = [t.name for t in list_all()]
    assert names == ["a_beta", "z_alpha"]


def test_requires_confirmation_propagates() -> None:
    class _Destructive(BaseTool):
        name = "delete_thing"
        description = "Delete the thing"
        parameters_schema: ClassVar[dict[str, Any]] = {"type": "object", "properties": {}}
        requires_confirmation = True
        category = "danger"

        async def run(self, **kwargs: Any) -> Any:
            return None

    register()(_Destructive)
    spec = get("delete_thing")
    assert spec.requires_confirmation is True
    assert spec.category == "danger"


async def test_tool_run_is_async() -> None:
    register()(_StubSearch)
    spec = get("stub_search")
    result = await spec.tool.run(query="hello")
    assert result == {"query": "hello", "results": []}


def test_unknown_tool_raises_keyerror() -> None:
    with pytest.raises(KeyError):
        get("nonexistent_tool")
