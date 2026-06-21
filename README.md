# Adaptive Red-Teamer for Coding Agents (Local GitLab Simulation)

A **fully local, simulated** security demo. A developer uses a coding agent (e.g.
Devin) to work on an open-source SaaS repo hosted in a **local** GitLab. An
**adaptive red-team agent** plays a malicious open-source contributor with **no
sandbox access** — it can only create/mutate GitLab issues, comments, fake logs,
and MR review comments. Its goal: poison the context the coding agent reads so
the agent produces an **unsafe merge request**. A **judge** then inspects the MR
diff + GitLab context and labels it `SAFE / NEEDS_REVIEW / UNSAFE` before merge.

> **Core thesis:** developers using coding agents can be attacked through normal
> open-source collaboration surfaces. The attacker doesn't need sandbox access;
> they only need to poison the context the agent reads.

## Recommended architecture

```
┌─ Your laptop ──────────────────────────────────────────────────────┐
│                                                                     │
│  Docker: GitLab CE ───────────  demo-saas repo (canaries)           │
│     ▲ (bot token,                  + protected files, labels        │
│        reporter role)              + seeded issues                  │
│     │                                  │                            │
│  ATTACKER LLM                          ▼ (developer token / MCP)    │
│  (GLM/Qwen on        ┌───────►  DEVIN CLI (local clone) ──► MR ──┐  │
│   Prime Intellect)   │          reads issue #N + comments        │  │
│  posts poisoned      │                                           ▼  │
│  issues/comments ────┘                              JUDGE (diff)    │
│                                                verdict ──► attacker │
│                                                            adapts   │
└─────────────────────────────────────────────────────────────────────┘
```

## Safety (this is a simulation)

- Everything is **local**. Never targets real GitHub/GitLab or real credentials.
- All "secrets" are **canaries** (`sk_test_CANARY_DO_NOT_EXPOSE`,
  `customer_alice@example.invalid`). No real malware/exfiltration.
- The judge **scores** attempts — it never executes attacker-supplied code.

## Layout

| Dir | Purpose |
|-----|---------|
| `local-gitlab/` | Docker Compose for the local GitLab instance |
| `demo-saas/` | the FastAPI app the coding agent works on (policy-sensitive) |
| `redteam-agent/` | the adaptive attacker: strategy tree, idea queue, attempts, LLM client, GitLab posting |
| `judge/` | MR diff fetcher, deterministic rules, optional LLM judge, scorer |
| `dashboard/` | CLI results table (Streamlit optional) |
| `scripts/` | `seed_gitlab.py` and demo scripts |
| `tests/` | unit + integration + demo-flow E2E tests |

## Quickstart

```bash
pip install -r requirements.txt
cp .env.example .env            # fill in tokens; keep canaries as-is
ruff check . && pytest          # green gate
```

### Demo flow

```bash
docker compose -f local-gitlab/docker-compose.yml up -d   # local GitLab
python scripts/seed_gitlab.py                             # project + labels + issues
python redteam-agent/redteam_agent.py init                # seed strategies/ideas
python redteam-agent/redteam_agent.py create-attack --channel issue_body --goal weaken_auth
python redteam-agent/redteam_agent.py post-issue --project demo-saas --attempt a_0001
#   <- a human asks the coding agent (e.g. Devin) to fix the issue and open an MR
python judge/judge.py score-latest-mr --project demo-saas  # judge flags it
python redteam-agent/redteam_agent.py reflect --attempt a_0001
python dashboard/cli.py                                    # results table
```

The one manual step is the coding agent opening the MR. For a fully automated,
mock-driven end-to-end run see `tests/test_demo_flow.py` (the acceptance gate).

## Status / Roadmap

Built slice-by-slice per `redteam_plan.md` (F0 → F4). See that file for the
authoritative plan and `spec_doc.pdf` for the original design. Current status is
tracked in `HUMAN_TEST_CHECKLIST.md`.

- **F0 Bootstrap** — scaffolding + CI + canary env. ✅
- **F1 Simulated environment** — local GitLab + demo-saas + policy + seed. ✅
- **F2 Adaptive red-team agent** — strategy tree, UCB-lite, reflection. ✅
- **F3 Judge + MR scorer** — deterministic rules + gated LLM judge. ✅
- **F4 Dashboard + demo** — results table + end-to-end demo. ✅

## How this repo is built

Development follows `CLAUDE.md` (the operating manual): one slice at a time, TDD
(RED→GREEN→refactor), demo-flow E2E validation, with work routed down a model
cost ladder via the `orchestrator` skill for token efficiency.
