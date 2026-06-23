"""LangSmith tracing configuration. See SPEC US-1.15.

Graceful by design: if ``LANGSMITH_API_KEY`` is set, tracing is enabled by
exporting the env vars the LangChain/LangGraph runtime reads automatically; if the
key is absent this is a clean no-op — no tracing, no error. Phase 1 runs on the
free tier (5K traces/month); absence of a key must never break the agent.

This module only sets environment variables — it deliberately does NOT import the
``langsmith`` SDK. The SDK arrives with ``langgraph`` in the agent slice and reads
these vars at runtime; centralizing the on/off gate here keeps the graph code clean
and means the no-key path needs no third-party import.

Env-var names are the current LangSmith names (``LANGSMITH_*``), which superseded
the legacy ``LANGCHAIN_*`` names. (Context7 verification was blocked by the approval
gate in the authoring session — re-confirm against LangSmith docs if traces don't
appear.)
"""

from __future__ import annotations

import os

from jarvis.core.logging import get_logger
from jarvis.core.settings import get_settings

log = get_logger(__name__)

_DEFAULT_PROJECT = "jarvis"


def configure_tracing() -> bool:
    """Enable LangSmith tracing iff an API key is configured.

    Returns ``True`` if tracing was enabled, ``False`` if it was skipped (no key).
    Never raises — observability must not break the hot path.
    """
    key = get_settings().langsmith_api_key
    if key is None:
        log.debug("langsmith_tracing_disabled", reason="no_api_key")
        return False

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = key.get_secret_value()
    os.environ.setdefault("LANGSMITH_PROJECT", _DEFAULT_PROJECT)
    log.info("langsmith_tracing_enabled", project=os.environ["LANGSMITH_PROJECT"])
    return True
