# Slice Progress

> Living document. Maintained by the [`slice-lifecycle` skill](../.claude/skills/slice-lifecycle/SKILL.md) at slice boundaries and end-of-session. Captures per-slice decisions, machine-local notes, and carry-over work between sessions.
>
> Not to be confused with a future top-level `PROGRESS.md` that tracks phase-level status (planned in Slice 6 per `docs/decisions/phase-1-plan.md`).

## Current state

| Field | Value |
|---|---|
| Phase | Phase 1 — Calendar Agent |
| Last closed slice | **Slice 1 — Foundation** (closed 2026-05-21) |
| Next slice | **Slice 2 — First working agent (read-only calendar)** |
| Local dev stack | ✅ all 4 containers healthy (api, worker, postgres, redis) |
| Last session date | 2026-06-23 |
| Working tree | clean; `origin/main` == local; no open PRs / no other branches |

## Slice 2 — in progress

> Started 2026-06-23. This session lands only the **isolated, no-operator-input leaf modules**
> of Slice 2 — the parts that don't touch the hot path and need no live stack / OAuth. The
> risk-first core (LangGraph graph, Google Calendar tool, `workers/tasks.py` rewire) and the two
> open-question spikes are deferred to a dedicated session with `make up` + operator inputs.

**Landed this increment:**
- `db/audit.py` (**US-1.13 partial**) — append-only `write_audit_log(...)` over the existing
  `AuditLog` model. Best-effort: a DB error is logged and swallowed, never breaks the caller.
  (Placed in `db/`, not `core/` — see decision in `phase-1-plan.md §Slice 2`.)
- `integrations/langsmith.py` (**US-1.15**) — `configure_tracing()`: sets the current `LANGSMITH_*`
  env vars when a key is present, clean no-op (returns `False`) when absent. Never raises. Sets env
  vars only — does **not** import the `langsmith` SDK (that arrives with `langgraph` in the graph
  slice), so no new dependency was added.

**TDD test list (this increment):**
```
[x] unit  test_write_audit_log_inserts_row
[x] unit  test_write_audit_log_each_status (success|failure|cancelled|pending)
[x] unit  test_write_audit_log_optional_fields_default_none
[x] unit  test_write_audit_log_swallows_db_error
[x] unit  test_langsmith_disabled_when_no_key
[x] unit  test_langsmith_enabled_when_key_present
[x] unit  test_langsmith_respects_existing_project
[x] unit  test_langsmith_never_raises
[ ] (gated) integration test_audit_real_insert — deferred until the dev stack is up this session
```
All unit tests green: **85 passed**; ruff + ruff-format clean; mypy `--strict` clean (34 files).

**Context7 research notes:** Attempted for `langsmith` (env-var names) but the Context7 MCP call was
blocked by the approval gate in this autonomous session. Proceeded with established names
(`LANGSMITH_TRACING` / `LANGSMITH_API_KEY` / `LANGSMITH_PROJECT`, which superseded `LANGCHAIN_*`).
**Re-verify against LangSmith docs when wiring the graph** if traces don't appear.

**Carried forward to the Slice 2 "core" session:**
- Spike: `langgraph-checkpoint-postgres` async compatibility with the SQLAlchemy 2.0 async session.
- Spike: confirm system+tools prompt crosses Gemini's ~1K-token implicit-cache threshold.
- The LangGraph graph (`agents/graph.py`/`nodes.py`), `integrations/google_calendar.py`,
  `scripts/authorize_google.py`, `tools/calendar/list_events.py`, the `workers/tasks.py` rewire,
  and `core/llm_budget.py`.

## Slice log

### Slice 1 — Foundation — closed 2026-05-21

**What landed** (per `docs/decisions/phase-1-plan.md` §Slice 1):
- `core/settings.py` additions: `GEMINI_API_KEY`, `GROQ_API_KEY`, `LANGSMITH_API_KEY`, `FERNET_KEY` (all `SecretStr | None`; fail-fast at first use, not at boot)
- `core/datetime.py`: `now_jerusalem()`, `to_jerusalem()`, `to_utc()`, `format_for_prompt()` with Israel-DST boundary tests
- `tools/base.py`: `BaseTool` ABC + `ToolDefinition` + `ToolRegistry` singleton with `register()` / `get()` / `list_for_llm()`
- `agents/llm_router.py`: skeleton for provider selection (default Gemini, `complexity_hint=trivial` → Groq, Hebrew → pin Gemini). Real SDK calls raise `NotImplementedError` until Slice 2.
- `prompts/system_v1.md` + `core/prompts.py` loader
- Alembic initialized with migration `0001_phase_1_initial` — tables: `audit_log` (partitioned by month, 12 monthly partitions May 2026 → April 2027), `messages`, `oauth_credentials`. **Not** in this slice: `semantic_facts`, `procedural_patterns` (Phase 2), `langgraph_checkpoints` (deferred — see open questions).

**Acceptance gate** (per phase plan):
- [x] 74/74 unit tests pass
- [x] ruff check + format: clean
- [x] mypy `--strict` over 32 source files: clean
- [x] `alembic upgrade head` works on a clean DB (after Dockerfile fix — see Decisions)
- [x] `ToolRegistry.list_for_llm()` emits valid Gemini-compatible JSON schemas
- Operator-visible win: N/A (internal slice)

**Decisions made during this slice:**
- Fernet was missed in the initial Slice 1 PR — no `FERNET_KEY` in `.env.example`. Patched into PR #1 before merge.
- **Dockerfile gap discovered locally:** Dockerfile copied `src/` but not `alembic.ini` or top-level `migrations/`. `alembic upgrade head` inside the container fails with `No 'script_location' key found`. Fixed (uncommitted) — added `COPY alembic.ini ./` + `COPY migrations ./migrations` after the deps-install layer so editing a migration doesn't bust the deps cache.

**Gotchas / surprises:**
- Native Postgres on host port 5432 + Docker holds 6379 on this machine → `make up` collides. Resolved via local-only `docker-compose.override.yml` (gitignored) using Compose v2 `ports: !reset []`. Tradeoff: cannot reach postgres/redis from host shell unless the override is edited.
- Two unpushed local-main docs commits (`architecture-charter`, `llm-architecture`) were never on origin. Rebased cleanly on top of the squashed Slice 1 merge.

## Local environment (machine-specific; **NOT in git**)

Notes specific to this dev machine. Reset when moving to a fresh machine.

| Item | Where | Notes |
|---|---|---|
| OAuth client JSON | `credentials/google_oauth_client.json` | Desktop-app type, `redirect_uris: ["http://localhost"]`. Original at `~/src/react-ex/place-picker/src/my-sec/credentials.json` — can be deleted now that it's copied. |
| Fernet key | `.env` `FERNET_KEY=…` | Generated 2026-05-21. **MUST also live in password manager.** Loss = encrypted refresh token in `oauth_credentials.encrypted_refresh_token` becomes unrecoverable (re-run `scripts/authorize_google.py` to recover — annoying, not catastrophic). |
| Telegram values in `.env` | placeholders | Real values live on prod server (`jarvis.dave-ail.cc`). DO NOT reuse the prod token locally — Telegram delivers webhooks to one URL only. |
| `docker-compose.override.yml` | repo root, gitignored | Drops host port mappings for postgres + redis. Edit to restore host access after stopping the native services. |

## Pending work (carry into Slice 2)

**Tree state:** clean as of 2026-06-23 — the Dockerfile/.gitignore changes and the two docs
commits noted in earlier sessions are all committed and pushed. Nothing tracked-and-dirty.

**Open questions to validate during Slice 2** (per phase-1-plan.md §Risks):
1. **`langgraph-checkpoint-postgres`** — confirm healthy + async-compatible with SQLAlchemy 2.0 async session. Spike before committing to the design.
2. **Gemini context caching** — confirm system+tools prompt hits implicit-cache 1K-token threshold. If not, switch to explicit.
3. **Tool registry import side-effect** — `tools/__init__.py` must import every tool module so decorators register before the worker dispatches.

## Operator inputs by slice (per phase-1-plan.md)

| Slice | Input | Status |
|---|---|---|
| 1 | none | — |
| 2 | Gemini API key | ✅ wired 2026-05-21 |
| 2 | Groq API key | ✅ wired 2026-05-21 |
| 2 | GCP OAuth client JSON | ✅ at `credentials/google_oauth_client.json` |
| 2 | LangSmith API key (optional) | ✅ wired 2026-05-21 |
| 2 | `FERNET_KEY` | ✅ generated + wired 2026-05-21 |
| 3 | none new | — |
| 4 | none new | — |
| 5 | none new | — |
| 6 | Final eval threshold confirmation (default 85%) | TBD |

## Quick verification (re-run anytime)

```bash
# Containers healthy
docker compose ps

# Migration applied — expect 12 monthly partitions
docker compose exec postgres psql -U jarvis -c "\dt" | grep -c audit_log_

# API health — expect {"status":"ok","redis":true}
docker compose exec api python -c \
  'import urllib.request; print(urllib.request.urlopen("http://localhost:8000/health").read().decode())'

# Test suite (requires .venv at .claude/worktrees/blissful-gauss-8f2442/.venv
# until a host venv is created; or run via `docker compose exec api pytest -q`)
.claude/worktrees/blissful-gauss-8f2442/.venv/bin/pytest -q tests/unit
```
