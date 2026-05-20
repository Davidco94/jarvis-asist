---
name: architecture-charter
description: Apply Jarvis's architectural charter — concrete Adopt/Reject/Defer/Open-Question decisions distilled from a forensic review of a production multi-tenant LLM voice-agent reference codebase ("talk-agents"). Use when designing a new module or seam (channels, memory, tools, settings, persistence, logging, retries), weighing whether to import a pattern from another codebase, deciding what to build vs defer vs skip, sizing the cost of a "small" addition (god-module risk), or when the user asks "how should we structure X" / "should we add Y now or later" / "is this premature for our scale". Complements the [[llm-architecture]] skill (general LLM engineering principles); this skill is Jarvis-specific and decision-oriented.
---

# Jarvis Architecture Charter

> Source: distilled from a forensic review of a production multi-tenant LLM voice-agent codebase ("talk-agents" — ~10k-line god module + several cleanly-bounded support modules). The full archaeology lives in `~/Desktop/jarvis-engineering-charter.md`. Use the lists below as decision shortcuts; treat the Open Questions as real items that need answers as Jarvis grows.

## How to use this

Before adding a new module/seam, or accepting a pattern from elsewhere:

1. Is it on the **Adopt** list? → use the "first step" pattern, don't reinvent. Cite the talk-agents reference if you need to see what "good" looks like.
2. Is it on the **Reject** list? → talk-agents already paid the cost; don't repeat it. If you think your case is different, write down why before proceeding.
3. Is it on the **Defer** list? → check whether the trigger has fired. If not, don't build it yet.
4. Is it an **Open Question** still? → surface to the operator, don't quietly default.

Also cross-check the constraints this charter assumes: **single user, ~50 NIS/month LLM budget, single-process worker, Telegram-first with possible voice later, Hetzner ARM (CAX11) host.** If any of these change, parts of the charter need to be re-derived.

---

## 1. Adopt — patterns to bring in on day one

1. **Protocol-based I/O seams.** Define a `Channel` Protocol (`send`, `recv`) and a `Memory` Protocol (`write`, `recall`) before writing Telegram or pgvector code. Telegram becomes `TelegramChannel(Channel)`; voice later becomes `VoiceChannel(Channel)`; the agent core imports neither. *Why here:* voice is on the table — committing to a Protocol now is the difference between "add voice in a week" and "rewrite in a month." *First step:* `src/jarvis/core/channel.py` with a 10-line `Protocol` before any new Telegram code lands.
2. **Tools as data, with a JSONSchema you own.** A tool is a `(callable, schema_dict)` pair registered in a `Registry`. No decorator framework, no auto-introspection of Python signatures. *Why here:* Anthropic tool-use wants explicit schemas; the schemas will iterate weekly. *First step:* one `register_tool(fn, schema)` function and 3 hard-coded tools (e.g. `calendar.list`, `email.search`, `memory.recall`). (Reference: `talk-agents/tool_executor.py:439-448`.)
3. **Compact tool results before re-feeding to the model.** Apply a `MAX_TOOL_RESULT_CHARS` cap and a per-tool reducer that extracts the meaningful payload. *Why here:* every email/calendar event will contain HTML/metadata noise that bloats Haiku context. *First step:* a `compact(tool_name, raw_result) -> str` dispatcher. (Reference: `talk-agents/tool_executor.py:55-120` — Langflow nested-shape detector + 4000-char hard cap.)
4. **Retry queue + file-fallback for any cross-process write.** In-memory bounded queue, exponential backoff, circuit breaker on N consecutive failures, file fallback for critical event types, self-recovery when primary heals, flush-to-fallback on close. *Why here:* self-hosted ARM box means transient blips are guaranteed; losing a "remember this" event because Postgres restarted is unacceptable. *First step:* wrap the `Memory.write` implementation in a transport interface + retry queue. (Reference: `talk-agents/session_tracker.py:137-330` — the cleanest module in the source repo.)
5. **One `Settings(BaseSettings)` module, read once at startup.** Already enforced by [CLAUDE.md](../../../CLAUDE.md) rule §9, but tighten further: a `model_post_init` that asserts every required credential exists. *Why here:* tight budget means a silently-misconfigured key falling back to a wrong model can burn a month of budget. Fail-fast on bad config. *First step:* extend `core/settings.py` with explicit assertions; never lazy-resolve credentials.
6. **Surface tool errors to the LLM, not just the user.** Every tool returns `Union[Success, Error]`; the loop feeds errors back as a tool result, not a Python exception. Haiku can self-correct ("retry that, or apologize to the user"). *Why here:* a single user with patience wants the assistant to self-correct, not lock up. *First step:* every tool returns a typed result; the agent loop catches `ToolError` once and feeds it back as a tool-call result. (Reference: `talk-agents/tool_executor.py:420-437`.)
7. **A `_fire_and_forget` helper with task tracking.** Hold tasks in a module-level `set`; remove via `add_done_callback`. *Why here:* background memory-consolidation jobs will exist; orphan tasks get GC'd mid-await and cause silent data loss. *First step:* one module-level helper in `core/`, not nested inside any function. (Reference: `talk-agents/main.py:6075-6080` — but note the source repo redefined it nested 3,000 lines deep; don't.)
8. **Document version pins with the bug they fix.** Every `==` pin gets a comment explaining what breaks otherwise. *Why here:* solo project — future-you needs the breadcrumb. *First step:* a `# Pinned because: ...` template, applied retroactively to any current `==` pin. (Reference: `talk-agents/pyproject.toml:12-21` — the single best in-repo documentation of the source repo.)

## 2. Reject — patterns wrong for Jarvis's constraints

1. **Dynamic tool definitions stored in a database with Jinja-templated URLs/bodies.** Beautiful for a multi-tenant SaaS where customers configure their own tools through a UI. Catastrophic overhead for a single-user assistant. *Your constraint:* one user, code IS config. Hard-code tools in Python; iterate by editing files, not DB rows.
2. **Two-pass templating + manual JSON escaping** (e.g. `$session_id` pre-pass, then Jinja2, with `json.dumps(s)[1:-1]` for embedded strings). Solving a problem you don't have. *Your constraint:* tool bodies are Python with `httpx` kwargs; no template engine needed at all.
3. **Redis pub/sub bridging an HTTP API to an async worker.** Necessary when a stateless FastAPI process needs to talk to a long-running external worker. *Your constraint:* Celery already exists for off-webhook work; one broker (Redis-as-Celery-broker) is enough. Don't add a second messaging pattern on top.
4. **A "fallback to default model" cascade** (`org → env defaults → hardcoded fallback`). Designed for "the service must never 500." *Your constraint:* on a tight LLM budget, you want fail-fast when config is wrong, not "silently spent 20 NIS on the wrong tier." Crash-on-missing-key is correct here.
5. **Mode-flag branching as a control-flow style** (e.g. `is_chat_mode`, `is_live_assistant`, `is_sip_session`, `voice_mode in (...)` checked 27× in one function). *Your constraint:* one channel at a time. If voice is added, it's a separate `Channel` implementation, not a flag inside the loop.

## 3. Defer — worth doing eventually, not yet

1. **Structured logging with correlation IDs threaded through async.** Jarvis already uses `structlog` — extend later. *Trigger:* the first time you cannot reconstruct what Jarvis did at 3am from a single Telegram message ID. Then bind a `request_id` at message ingest and propagate.
2. **A `FakeLLM` test harness.** *Trigger:* the second time the agent loop breaks and the failing prompt is unknown. Then add `tests/llm_fixtures/` with recorded request/response pairs.
3. **Per-tool circuit breakers** (talk-agents-style `_GenderAPICircuitBreaker`). *Trigger:* the first time a flaky tool burns Haiku tokens by being retried in a tight loop within one conversation.
4. **Output-guard LLM pass** (a second model gating every reply). *Trigger:* a Jarvis token is shared with another human, or Jarvis gains autonomous outbound-email/IM ability. Until then, the operator is the guard.

## 4. Open questions still unresolved

These need explicit answers — do not let them quietly resolve to a default.

1. **Multi-day Telegram conversation context.** talk-agents sessions are minutes long; full transcript fits in context. Jarvis will exceed Haiku's window in week two of real use. Pick a strategy *before* it bites: sliding window with summary-of-summaries, retrieval-by-recency from pgvector, or hybrid.
2. **Tool result vs. memory write boundary.** When Jarvis books a calendar event, the result is also a fact worth remembering. talk-agents has no equivalent (session-amnesiac by design). Decide: do tools auto-write to memory, does the agent loop do it, or both with explicit annotation?
3. **How tool calls surface to the user in Telegram.** talk-agents emits tool calls on a LiveKit data channel for a React frontend. Telegram has no equivalent. Choose: status messages per tool call ("📅 checking calendar..."), silent, or use Telegram's "typing..." indicator. UX decision, not a code decision.
4. **Voice channel: LiveKit/PSTN, or local STT/TTS on Hetzner?** talk-agents is the maximalist answer (LiveKit + multi-provider STT/TTS + VAD + turn detector). If Jarvis goes that route, talk-agents becomes a reference architecture, not just engineering wisdom. If local (faster-whisper + Piper on the ARM box), almost none of the voice complexity in talk-agents applies.
5. **Guard layer trust.** talk-agents wraps input + output guards because it's public-facing. Single-user Jarvis arguably needs neither. But: what's the blast radius when Jarvis hallucinates and emails the wrong person? Decide where the rails are *before* outbound side-effects ship.

---

## Anti-pattern radar (god-module risk)

The source repo's `main.py` is 9,690 lines, with one 3,200-line `entrypoint()`. The slide from "small file for now" to "9k-line god module" happened gradually. Triggers to refuse early:

- A function reaches 200 lines → split.
- A module reaches 500 lines → consider extracting.
- Inline `import` statements appearing inside functions → move to top of file unless there's a documented reason (slow optional import).
- A new mode/branch flag added to an existing function instead of a new implementation of a Protocol → stop, reconsider.
- `except Exception as e: logger.error(...)` becoming the default pattern → introduce a typed exception (`LLMError`, `ToolError`, `MemoryError`) instead.

## Where the source material lives

The 9-lens forensic review (boundaries, state, tool calling, config, errors, testing, code quality, smells, docs) lives in `~/Desktop/jarvis-engineering-charter.md`. Reach for it when you need the *reasoning* behind a charter item — e.g., "why is retry-queue-with-file-fallback worth copying wholesale?" The lens write-ups carry the file:line citations into the talk-agents source.
