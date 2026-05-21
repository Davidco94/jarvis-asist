---
name: slice-lifecycle
description: Apply at every slice boundary in Jarvis Phase 1+ — beginning a new slice OR wrapping one up OR closing a session. Triggers on phrases like "ready for Slice N", "starting Slice N", "begin Slice", "let's start Slice", "wrap up Slice", "finishing Slice N", "close Slice", "end of session", "what files should I review", "what's the current state of the project", "orient me", or whenever the operator asks for a project status snapshot. Runs a deterministic ritual — read the authoritative files, write a TDD test list before code, research Context7 for industry best practices on new deps/patterns, and update docs/SLICE_PROGRESS.md at slice close. This is the only correct way to start or end a slice in this repo.
---

# Slice Lifecycle Ritual

> Source: requested by the operator on 2026-05-21 to enforce a consistent orientation + retrospective pattern across sessions. The slicing model is defined in [`docs/decisions/phase-1-plan.md`](../../../docs/decisions/phase-1-plan.md). The living state lives in [`docs/SLICE_PROGRESS.md`](../../../docs/SLICE_PROGRESS.md).

## When to apply

**Mode A — Slice start.** Operator says any of:
- "ready for Slice N", "starting Slice N", "begin Slice N", "let's start Slice N"
- "orient me on the project", "what's the current state", "what files should I review"
- A new session begins and the conversation looks like ongoing slice work

**Mode B — Slice end / session end.** Operator says any of:
- "wrap up Slice N", "close Slice N", "finishing Slice N"
- "end of session", "before we stop", "save state"
- All acceptance-gate checks for the active slice just passed

If unsure which mode, **ask**: "Starting a new slice, or wrapping the current one?"

## Mode A — Slice start

### Step 1: Read these files, in this order

Do not skip. Each file answers a question the next one assumes.

1. [`CLAUDE.md`](../../../CLAUDE.md) — load-bearing rules. Violations here block merges; keep them in mind as code gets written.
2. [`docs/PRODUCT_SPEC.md`](../../../docs/PRODUCT_SPEC.md) — skim sections that match this slice's user stories (`US-1.X`). Confirm acceptance criteria match the slice plan.
3. [`docs/ARCHITECTURE.md`](../../../docs/ARCHITECTURE.md) — skim the module sections the slice will touch. Confirm layering (`api → workers → agents → tools → integrations → core`) is respected.
4. [`docs/decisions/phase-1-plan.md`](../../../docs/decisions/phase-1-plan.md) — read this slice's section IN FULL. Pay extra attention to "Risks & open questions".
5. [`docs/SLICE_PROGRESS.md`](../../../docs/SLICE_PROGRESS.md) — full. The previous slice's `Open questions to validate` are inputs to this slice.
6. `git log --oneline -20` + `git status --short` — confirm working tree state matches what `SLICE_PROGRESS.md` claims.
7. Any decision doc referenced by this slice in `docs/decisions/` (e.g., `llm-provider.md`, `oauth-mode.md`).

### Step 2: Restate the slice goal

In your reply to the operator, surface:
- The slice number and name
- The "Operator-visible win" sentence (verbatim from the plan)
- The acceptance gate (verbatim)
- A bullet list of every concrete deliverable in this slice

If anything in your read conflicts with the plan, **flag it before coding**. Plan changes are operator-approved, not assistant-approved.

### Step 3: Write the TDD test list FIRST

Before any code, produce a checklist of tests that must pass before the slice can close. Drive each test from the acceptance gate, the user-story acceptance criteria, and the slice's risks.

Format:

```
TDD test list — Slice N

[ ] test_X: <one sentence describing the assertion>
[ ] test_Y: ...
[ ] manual: <any operator-visible end-to-end check>
```

Categorize each:
- **unit** — pure, fast, no Postgres/Redis/network
- **integration** — needs the dev stack (`make up`) and is gated by `-m integration`
- **manual** — operator pushes buttons; cannot be automated this slice

Place the list at the top of [`docs/SLICE_PROGRESS.md`](../../../docs/SLICE_PROGRESS.md) under a new heading `### Slice N — in progress`. This is the slice's contract with itself.

### Step 4: Research best practices via Context7 — BEFORE writing code

For every new library or pattern this slice introduces, query Context7. **This is not optional and not deferred to the end** — researching after the code is written is "tests-after" with extra steps.

Use the `context7-mcp` skill (already loaded) or the `mcp__context7__resolve-library-id` + `mcp__context7__query-docs` tool pair directly.

For each library, ask Context7 at least:
1. Current recommended API surface for the operation we need (e.g., "async usage of langgraph-checkpoint-postgres with asyncpg")
2. Recent breaking changes / migration notes (training data is often months behind)
3. Security caveats and known footguns
4. Idiomatic patterns the maintainers endorse (helps avoid bespoke code that ages badly)

Record the Context7 findings in [`docs/SLICE_PROGRESS.md`](../../../docs/SLICE_PROGRESS.md) under the in-progress slice heading as `**Context7 research notes:**`. Include the library `/org/project` ID for traceability.

If Context7's recommendation conflicts with the slice plan, **flag it**. The plan is older than Context7's snapshot; the plan might be wrong.

### Step 5: Hand off to coding

End the orient step with a one-page brief in your reply:

```
Slice N — orientation complete.

Goal: <operator-visible win>
Acceptance gate: <gate>
Deliverables: <bulleted list>

TDD test list: <count> tests (X unit / Y integration / Z manual)
Context7 research: <one line per library checked>
Open from previous slice carried in: <list or "none">
Decision flags: <items that need operator input before code>

Ready to start? Y/N
```

Wait for "Y" before writing code.

## Mode B — Slice end / session end

### Step 1: Verify the TDD test list

Walk the test list from `SLICE_PROGRESS.md` ("Slice N — in progress" section). Each item must be checked off OR explicitly deferred with operator approval. **No silent skips.**

Run, in order, from the repo root:

```bash
make test
make lint
make typecheck
```

All must be green. If any are red, the slice does NOT close — fix or defer.

### Step 2: Run the slice's acceptance gate end-to-end

Manually execute every step listed under the slice's "Acceptance gate" in `phase-1-plan.md`. Capture results in `SLICE_PROGRESS.md`.

For Slice 2+, this includes the operator-visible win — confirm it works against the real bot (prod or dev with ngrok).

### Step 3: Promote the in-progress section into the slice log

Rewrite the "Slice N — in progress" heading as "Slice N — closed YYYY-MM-DD" and move it into the **Slice log** section of `SLICE_PROGRESS.md`. Include:

- What landed (deliverables list)
- Acceptance gate result (every checkbox checked or annotated)
- Decisions made during the slice (anything not in the original plan)
- Gotchas / surprises (things the next slice's operator needs to know)
- Context7 research notes (kept for future audit)

Update the top-of-file `Current state` table.

### Step 4: Second-pass Context7 cross-check (optional, recommended)

For any non-trivial new code, spot-check Context7 once more — "did we miss a more idiomatic pattern?" If yes and it's small, fix it now. If it's larger, log as tech debt in the `Pending work` section of `SLICE_PROGRESS.md` for the next slice to consider.

### Step 5: Clean the tree + commit

Before closing the slice:
- All slice code committed
- `SLICE_PROGRESS.md` committed in the same series of commits as the slice work, **or** as the final "close slice N" commit
- `git status --short` shows nothing tracked-and-dirty

Per [`CLAUDE.md`](../../../CLAUDE.md) §Workflow, pre-commit hooks (ruff, mypy, gitleaks) run automatically. Do not pass `--no-verify` without operator approval.

### Step 6: Hand off

End the close step with:

```
Slice N — closed.

✅ Acceptance gate: all items met
✅ TDD test list: X/X passed (Y deferred with operator approval)
✅ SLICE_PROGRESS.md updated
✅ Tree clean, commits pushed

Open carries into Slice N+1:
- <list or "none">

Ready for Slice N+1? Y/N
```

## Anti-patterns (will be caught in review)

1. **Skipping the TDD list at slice start.** Tests-after is not allowed in this repo. The list is the slice's contract.
2. **Closing a slice without updating `SLICE_PROGRESS.md`.** Future sessions lose context; the cost compounds.
3. **Doing Context7 research at the end of the slice instead of the start.** You spent the slice solving the wrong problem with the wrong library version.
4. **Conflating "all tests pass" with "acceptance gate met".** Both are required, in that order. The acceptance gate includes the operator-visible end-to-end check.
5. **Closing a slice with uncommitted file changes.** Tree must be clean. If something can't be committed (e.g., generated artifacts), gitignore it explicitly.
6. **Treating the plan as scripture.** Context7 may surface a better approach than the slice plan named. Flag it to the operator; the plan can change.

## File reference

| File | Purpose | Updated by |
|---|---|---|
| [`docs/SLICE_PROGRESS.md`](../../../docs/SLICE_PROGRESS.md) | Living state — current slice, machine-local notes, carries, operator inputs | This skill at every slice start (in-progress section) and slice close (move to log) |
| [`docs/decisions/phase-1-plan.md`](../../../docs/decisions/phase-1-plan.md) | Approved slicing plan | Operator only (plan changes are operator-approved) |
| [`docs/PRODUCT_SPEC.md`](../../../docs/PRODUCT_SPEC.md) | User stories, acceptance criteria | Operator only |
| [`docs/ARCHITECTURE.md`](../../../docs/ARCHITECTURE.md) | Stack, ADRs, module boundaries | Operator only (ADRs may be appended by assistant with approval) |
| [`CLAUDE.md`](../../../CLAUDE.md) | Load-bearing rules | Operator only |
