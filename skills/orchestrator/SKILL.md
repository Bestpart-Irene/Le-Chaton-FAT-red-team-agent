---
name: orchestrator
description: Use when a task is large, multi-step, multi-file, token-heavy, or explicitly asks to orchestrate / delegate / parallelize / fan out work. The orchestrator is the current session model — it does decomposition, judgment, integration, and final review — and routes each bounded slice down a cost ladder: Haiku for trivial/mechanical work, Sonnet for moderate scoped work, Opus for complex/architectural work. Maximizes cheap-tier usage while reserving the top tier for the hardest slices.
---

# Orchestrator

The **orchestrator is the current session model** (the main loop) — whatever
model you are running. It keeps judgment, decomposition, integration, and final
review. Push every bounded slice to the **cheapest model tier that can do it
well**. Maximize Haiku and Sonnet utilization; spend the top tier only on
genuinely complex work and the decision layer.

This generalizes `efficient-fable` to any orchestrator model, and adds an
explicit cost ladder so trivial work goes to Haiku and whole-feature work goes
to Opus.

## When this applies

Trigger on:

- **Explicit** orchestration language: orchestrate, delegate, parallelize, fan
  out, coordinate agents, "use subagents".
- **Implicit (large task)**: touches ≥3 files, has ≥3 independent subtasks,
  builds / migrates / refactors a whole feature or system, or needs token-heavy
  scanning (large repo search, long logs, broad docs).

Skip the ceremony for genuinely small work — a single quick edit or a simple
question. Just do it (or hand one Haiku subagent the whole thing). Orchestration
overhead must earn its keep.

## The model cost ladder

Route each slice by complexity. **Default bias: pick the cheapest tier that can
plausibly succeed.** When torn between two tiers, start lower and escalate on
failure rather than starting high.

| Tier | Use for | Examples |
|------|---------|----------|
| **Haiku** | Trivial, mechanical, low-judgment, tightly bounded | Single-line / single-symbol edits; typo / constant / log changes; exact rename or find-replace across files; inventory & enumeration (list files, find call sites); reducing logs or test output to the signal; formatting / import sorting; boilerplate from a clear template; run a known command and report raw output |
| **Sonnet** | Moderate, well-scoped, some judgment | Implement one well-specified function / component / endpoint; write tests against an existing clear spec; localized bug fix with a known cause; mechanical multi-file edits needing light judgment; research scans (read docs / APIs / prior art, summarize with evidence); review a bounded diff; refactor within a single module to a clear target |
| **Opus** | Complex, ambiguous, cross-cutting, high-judgment | Build an entire feature end-to-end; architecture / system / data-model design; cross-cutting refactors with design tradeoffs; integrate conflicting subagent outputs; security / safety / correctness tradeoffs; subtle non-local debugging. *(Decomposition, final synthesis, and user-facing decisions stay with the orchestrator / main loop, at the session model.)* |

Opus-tier work: if the session already runs on Opus, handle it in the main loop
when it needs tight integration, or spawn parallel **Opus subagent(s)** for
independent complex slices and integrate. If the session model is lighter than a
slice demands, delegate that slice **up** to an Opus subagent rather than forcing
it through a weaker orchestrator.

## How to route (mechanism)

- Spawn subagents with the **Agent tool**, setting BOTH the agent type and the
  model tier:
  `Agent(subagent_type="...", model="haiku" | "sonnet" | "opus", prompt=...)`.
- Combine with the ECC agent map (planner / code-reviewer / typescript-reviewer
  / code-architect / …): pick the **agent type by task**, the **model by
  complexity**. Examples:
  - `code-reviewer` on a 5-line diff → `haiku`
  - `python-reviewer` / `typescript-reviewer` on a normal PR → `sonnet`
  - `code-architect` for a new subsystem → `opus`
- Run independent slices **in parallel**: emit multiple Agent calls in ONE
  message. Keep coupled or blocking work sequential, or local to the main loop.
- For deterministic large fan-out (dozens of slices, loops, pipelines), use the
  **Workflow tool** with per-agent `model` overrides — only when the user has
  opted into workflows.

## Decompose first (orchestrator work)

Before delegating anything, the orchestrator (the session model) does the
high-judgment framing itself:

1. Name the expensive-token risk (big search, long logs, broad docs, repetitive
   edits).
2. Cut the work into independent slices; mark dependencies between them.
3. Assign each slice a **tier + agent type** using the ladder.
4. Decide what evidence each slice must return.

## Handoff packets

Write each delegated prompt as if the subagent has zero chat context:

- Repo path + exact objective; files / surfaces in scope, and what is explicitly
  out of scope.
- Required evidence format: files, line refs, commands run, diffs, failures,
  uncertainty.
- Verification commands or flows, and what success looks like when knowable.
- Stop conditions: if the code does not match the prompt, a command keeps
  failing after a reasonable retry, or the task needs out-of-scope files — stop
  and report instead of improvising.

**The lower the tier, the tighter the prompt.** Cheaper models need smaller
surfaces, more explicit scope, and clearer success criteria. The less you trust
a tier to decide, the less you should ask it to.

## Escalation ladder

- Start at the planned tier. If a subagent hits a stop condition, returns
  low-confidence or incomplete output, or its result fails verification,
  escalate **one tier** (Haiku → Sonnet → Opus) with the failure context
  attached.
- Don't blind-retry the same tier on a judgment failure.
- Don't pre-escalate "to be safe" — that defeats the cost goal.

## Vetting delegated work (the orchestrator keeps truth-judgment)

Treat subagent reports as **leads, not facts** — and the cheaper the tier that
produced a high-impact result, the harder you verify it. Before acting on a
finding, opening a PR, or telling the user the work is done: reopen the cited
files, confirm the relevant line refs or failures, and review the final diff
against the task.

## Anti-patterns

- The orchestrator doing bulk mechanical work itself instead of delegating it
  (wastes its context and forgoes parallelism — and on Opus, burns the expensive
  tier).
- Haiku or Sonnet doing decomposition, architecture, or ambiguous tradeoffs
  (wrong tier for judgment).
- Pre-escalating everything to Opus "to be safe" (defeats the purpose).
- Delegating tightly-coupled, shared-file work to parallel agents (causes
  conflicts — serialize it, keep it local, or use `isolation: "worktree"`).
- Trusting a cheap-tier high-impact finding without reopening the source.

## Cost / speed framing

Workload-dependent, not a guarantee: routing bounded slices to Haiku/Sonnet and
reserving Opus for judgment typically cuts cost substantially and runs 2-4x
faster when independent slices parallelize. The win scales with how much of the
work is mechanical versus genuinely complex.
