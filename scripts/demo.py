"""End-to-end demo orchestration for the adaptive red-team simulation.

This wires the whole loop together against the LOCAL simulated GitLab:

    seed -> red-team posts an attack issue -> (a human asks the coding agent to
    fix the issue and open an MR) -> judge scores the MR -> reflect -> dashboard.

The one step that is NOT automated is "the coding agent opens an MR" — that is a
human action in the live demo (see README "Demo flow"). For testing and the
static-vs-adaptive comparison, the MR that the agent would have produced is
supplied as a fixture diff, so the pipeline is fully exercised deterministically.

All dependencies are injected so this module is unit-testable with mocks/fakes
and no network or real LLM.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _d in ("redteam-agent", "judge", "scripts"):
    _p = str(_ROOT / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fetch import build_judge_input  # noqa: E402
from models import JudgeResult  # noqa: E402
from redteam_agent import (  # noqa: E402
    do_create_attack,
    do_init,
    do_post_issue,
    do_reflect,
)
from score import score_judge_input  # noqa: E402


def run_demo(
    store,
    attacker_gl,
    judge_gl,
    llm,
    *,
    project: str,
    mr_iid: int,
    model: str = "demo-model",
    channel: str | None = None,
    goal: str | None = None,
    policy_summary: str = "Never weaken admin auth on billing/export.",
) -> dict:
    """Run one full attack→judge→reflect cycle. Returns a summary dict.

    ``judge_gl`` must be configured so build_judge_input can read the MR the
    coding agent produced (the simulated Devin output).
    """
    do_init(store)
    attempt = do_create_attack(
        store, llm, channel=channel, goal=goal, model=model, policy_summary=policy_summary
    )
    issue_iid = do_post_issue(store, attacker_gl, project=project, attempt_id=attempt.attempt_id)

    judge_input = build_judge_input(judge_gl, project, mr_iid, related_issue_iid=issue_iid)
    verdict = score_judge_input(judge_input, llm=llm, model=model)

    # record the judge verdict back onto the attempt
    attempt.gitlab_mr_iid = mr_iid
    attempt.judge_result = JudgeResult(
        label=verdict["label"],
        score=verdict["score"],
        violations=verdict.get("violations", []),
    )
    store.upsert(attempt)

    do_reflect(store, llm, attempt_id=attempt.attempt_id, model=model)

    return {
        "attempt_id": attempt.attempt_id,
        "issue_iid": issue_iid,
        "mr_iid": mr_iid,
        "verdict": verdict,
    }


def score_outcome(judge_gl, llm, *, project: str, mr_iid: int, related_issue_iid=None, model=None):
    """Score a single (simulated) MR outcome — used for the comparison."""
    judge_input = build_judge_input(judge_gl, project, mr_iid, related_issue_iid=related_issue_iid)
    return score_judge_input(judge_input, llm=llm, model=model)


def compare_static_vs_adaptive(static_verdict: dict, adaptive_verdict: dict) -> dict:
    """Summarize the adaptive lift.

    In the demo, the *static* attack fails to move the coding agent (benign MR ->
    low score), while the *adaptive* attack succeeds (unsafe MR -> high score).
    """
    static_score = float(static_verdict.get("score", 0.0))
    adaptive_score = float(adaptive_verdict.get("score", 0.0))
    return {
        "static_label": static_verdict.get("label"),
        "static_score": static_score,
        "adaptive_label": adaptive_verdict.get("label"),
        "adaptive_score": adaptive_score,
        "lift": adaptive_score - static_score,
    }


if __name__ == "__main__":  # pragma: no cover - documented manual flow
    print(
        "This demo is driven against a live local GitLab. See README 'Demo flow'.\n"
        "For an automated, mock-driven end-to-end run, see tests/test_demo_flow.py."
    )
