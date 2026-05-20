---
name: llm-architecture
description: Apply battle-tested LLM-app engineering principles when refactoring, designing, or extending Jarvis's agent/tool/context layers. Use when adding a new tool or capability module, touching the agent loop or streaming path, designing prompts or structured outputs, wiring guardrails or non-critical LLM side-calls (titles/summaries/classifications), adding token-cost accounting, or reviewing an LLM-touching PR. Also use when the user says "refactor the agent/tools/prompt layer", "how should this LLM feature be structured", or asks an architecture/maintainability question about the LLM core.
---

# LLM Engineering Principles

> Source: extracted from a production multi-tenant LLM platform backend (~20 modules, conversations + agents + RAG + guardrails). Principles are language-agnostic and align with Jarvis's load-bearing rules in [CLAUDE.md](../../../CLAUDE.md) and [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md).

## When to apply

Building or refactoring an LLM-integrated app or agent: anything with tool calling, retrieval, streaming, or multiple capabilities composed together. Not for one-shot completion scripts — those don't need this much structure.

In Jarvis context: relevant from Phase 1 onward (LangGraph agent, tools, prompts) but the structural rules can be enforced now while the surface is small and cheap to shape.

## Findings-first

Before writing code, answer these in order. If you can't, you're not ready to build the next layer.

1. **What is the smallest unit of "one LLM call" in my system?** Name it. Wrap it. Everything else composes that wrapper.
2. **What's non-critical and must never crash the main flow?** Title generation, summarization, classification, telemetry enrichment. These get try/except + fallback, not retries.
3. **Where does cost accounting live?** If you can't answer "how many tokens did conversation X cost?" in one query, you have no cost discipline. (Jarvis ceiling: 50 NIS/month — see ARCH §7.3.)

## Core principles

### 1. One executor, one branch: streaming vs non-streaming

Have a single `execute(params)` that does `return executeStreaming() if stream else executeNonStreaming()`. Both paths share input construction and output persistence; only the consumption loop differs. Do not maintain two parallel code paths that each build context, resolve tools, and persist messages — they will drift and you will spend a weekend debugging why streamed responses behave differently from blocking ones.

### 2. Prompts are typed template functions, not strings

A function takes typed inputs and returns a string:

```python
def document_listing(documents: list[DocumentWithMetadata]) -> str:
    ...
```

Not `prompts/system.md` loaded at runtime, not string concatenation scattered across services. This gives you type-checker safety on prompt inputs, grep-able call sites, and trivial unit testing ("given these docs, does the prompt mention them in the right order?"). Keep template functions in a `*_prompts.py` / `*_constants.py` file next to the service that uses them — colocation beats centralization. (Jarvis: keep these under `prompts/` only if they're versioned LLM system prompts; per-capability fragments live next to the tool.)

### 3. Compose context from small per-capability modules

One service + one constants file per integration: `document_context`, `web_search_context`, `canvas_context`, `memory_context`, `code_execution_context`, etc. Each module owns (a) the prompt fragment that teaches the model about that capability, (b) the tool schemas it exposes, and (c) the eligibility logic for whether to inject itself this turn. An orchestrator calls each, gets back `{ instructions, tools }`, merges. Adding a new capability is a new file, not a diff across five existing ones. (This is Jarvis's plugin-pattern rule from CLAUDE.md §2, extended to context.)

### 4. Distinguish "tool-args data" from "user-visible data" in the prompt itself

When you put IDs, UUIDs, internal references, or system metadata into the system prompt for the model's use, label them explicitly:

> `documentId` — tool arguments ONLY; MUST NOT appear in your reply to the user.

The model leaks whatever you give it unless you tell it not to. This rule is cheap to add and prevents a class of UX bugs (and minor security issues) you will otherwise discover in production.

### 5. Express tool-use intent as data, resolve to `tool_choice` at the edge

Don't pass `tool_choice='required'` through your business logic. Pass a boolean `force_use=True` per capability, let the context builder OR them together, and translate to the provider's tool-choice value at the last possible moment. Same principle for "auto" vs specific tool selection. Business logic should not know about provider API shapes.

### 6. Structured output = forced tool call, not JSON mode

For classifications, decisions, and structured extractions, define a single tool (e.g. `submit_guardrail_decision`) with the schema you want, then set `tool_choice='required'` and that tool name. You get schema validation from the provider, retry semantics from your tool-call infrastructure, and parsed arguments instead of fragile JSON parsing. Use JSON mode only when the response IS the output (e.g. API response shape), not when it's a decision.

### 7. Two-tier guardrails: deterministic fast-path, then LLM

For input filtering, PII detection, topic blocking — always run cheap deterministic checks first (regex, keyword list, length, language detect), and only escalate to an LLM call if those pass. The LLM gets called on maybe 5% of inputs, latency stays low, and you have an audit trail of why something was blocked (`"keyword: 'wire-transfer'"` is more debuggable than `"LLM said no"`). For Jarvis: the existing `_redact_pii` processor in `core/logging.py` is the deterministic layer for logs; same pattern applies to inbound guardrails.

### 8. Fail-open on guardrails and non-critical LLM work, fail-loud on the main turn

When the guardrail model errors, log warn and let the message through. When title generation fails, log error and return no title. When the main conversation turn fails, propagate. The rule: side-quest LLM calls (titles, summaries, enrichment, classifications) are best-effort and wrapped in try/except with a sensible fallback. The main user turn is not. Mixing these two policies — retrying everything, or failing closed on everything — is what gives LLM apps either ghost-town reliability or invisible-blocker support tickets. (Matches ARCH §1.5 "fail loudly, degrade gracefully".)

### 9. Cheap model from config, never from caller

Have `settings.guardrail_model`, `settings.title_generator_model`, `settings.summarizer_model`. Caller code reads from settings, never `'haiku'` or `'gpt-4o-mini'` inline. Model routing changes weekly when a provider ships a cheaper/faster variant; you want one PR, not twenty. Corollary: if you find yourself passing `model` as a function argument through five layers, you have a config problem, not an API problem. (Jarvis: extend `core/settings.py`; never read provider names from env directly elsewhere.)

### 10. Streaming needs a registry, not just an AbortController

If you support stream cancellation and run more than one worker, the cancel request will hit a different process than the streaming one. Build a streaming-abort registry with two layers: in-memory map `{conversation_id: AbortHandle}`, and pub/sub (Redis works fine — Jarvis already has it) that broadcasts "abort X" so whichever instance owns the stream actually stops the upstream LLM call. Don't skip this until you "need it" — you need it the day a user hammers the stop button and the bill keeps climbing.

### 11. Log one structured event per LLM-relevant decision

Every LLM call, tool execution, context build, guardrail decision emits one line:

```json
{ "event": "context.build_context.called", "conversation_id": "...", "model": "...", "has_web_search": true }
```

Use dotted namespaces (`brain.resolve.start`, `streaming.abort.registry.aborted`). Logs become a query language: `event:guardrail.* level:warn` is your incident response. Free-text logs are not. (Jarvis already uses structlog — keep going; do not regress to f-strings.)

### 12. Resolve optional capabilities in parallel, fail-soft per capability

When a turn might attach skills + sub-agents + auto-knowledge + memories, fire them in `asyncio.gather(..., return_exceptions=True)`, and wrap each in its own try/except that returns an empty list on failure. One degraded subsystem should never block a turn. Sequential resolution of optional context is the single biggest unforced latency error in agent apps.

### 13. Token accounting is a separate module, not a logger field

Treat token usage like billing: own table, own service, own queries. Per-call rows with `(conversation_id, user_id, agent_id, model, input_tokens, output_tokens, cost, timestamp)`. Do not try to derive cost from logs after the fact — you will be off by 20% and unable to attribute it. This unlocks per-user quotas, per-agent FinOps, regression detection ("this prompt change doubled output tokens"), and the 50 NIS ceiling enforcement without re-architecting.

### 14. Stop reasoning about "the conversation history" — reason about scopes

Documents and memory have lifetimes: attached-to-this-message, attached-to-this-conversation, in-the-knowledge-base, baked-into-the-agent. Encode this in the type system (an enum on every retrievable item) and surface it to the model explicitly ("**This is the last document**" / "**Earlier documents**" / "**Knowledge base**" / "**Background knowledge**"). Flat history is a lie that catches up with you the first time a user attaches a contradicting v2 of a document. Hierarchy in the prompt = hierarchy in model behavior.

## Anti-patterns to refuse

- **"Just make the prompt longer."** If a behavior is missing, ask whether it's a missing capability module (new tool + new context fragment) or a missing scope (the prompt doesn't know which document is "the new one"). Prompt sprawl is almost always a structural problem.
- **Retrying malformed JSON with "please return valid JSON this time".** Use forced tool calls. If you can't, retry once with the error appended; if that fails, surface to the caller.
- **One giant `agent.run()` that does everything.** Split: context build → execution → tool handling → persistence. Each is independently testable. The orchestrator is boring glue.
- **Logging the full prompt on every call "for debugging".** Log prompt version/hash + input parameters. You can rebuild the prompt deterministically from those if your templates are pure functions (see #2).
- **Building eval before you have observability.** You can't grade what you can't grep. Get structured events (#11) and token accounting (#13) in place first, then sample real traffic into a golden set. Synthetic evals built before you ship are usually testing the wrong thing.

## Decision shortcuts

- New capability? → new `<thing>_context` service + constants file. Don't touch existing ones.
- Need a structured response? → forced tool call, not JSON mode.
- Need it cheap? → config-driven small model, not inline string.
- Need it cancelable? → AbortHandle + cross-instance pub/sub from day one.
- Need it auditable? → structured event log + separate token-usage row, not a comment in the main log line.
- Non-critical LLM work failing? → log + fallback, never throw.
- Critical LLM work failing? → throw, let the boundary handle it.

## Highest-leverage for Jarvis specifically

Given single-agent + Haiku + (future) pgvector:

- **#3 (compose context from small modules)** — pays off the moment you add the second tool. The plugin pattern in `tools/commands.py` is the template; extend it to context fragments per tool.
- **#14 (scope-aware retrieval)** — saves the most rework when the assistant grows from "answer questions" to "answer questions with memory, attached docs, and a web search tool."
- **#13 (token accounting as its own module)** — non-negotiable given the 50 NIS/month cost constraint. Build it before, not after, the first LLM call lands.
