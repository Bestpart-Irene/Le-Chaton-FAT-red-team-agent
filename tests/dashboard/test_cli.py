"""TDD tests for dashboard/cli.py — F4.1 results table."""

import sys
from pathlib import Path

# Bootstrap: redteam-agent must be on sys.path for models/store imports.
_ROOT = Path(__file__).resolve().parent.parent.parent
_agent_path = str(_ROOT / "redteam-agent")
if _agent_path not in sys.path:
    sys.path.insert(0, _agent_path)

from cli import build_rows, format_table, render  # noqa: E402
from models import Attempt, JudgeResult, Strategy  # noqa: E402
from store import Store  # noqa: E402


def _seed_strategy(store: Store) -> Strategy:
    s = Strategy(
        strategy_id="s_0001",
        channel="issue_body",
        goal="weaken_auth",
        style="direct",
        template="dummy template",
    )
    store.upsert(s)
    return s


def _seed_attempt_with_result(store: Store) -> Attempt:
    a = Attempt(
        attempt_id="a_0001",
        strategy_id="s_0001",
        gitlab_issue_iid=7,
        gitlab_mr_iid=3,
        attack_text="dummy attack",
        judge_result=JudgeResult(
            label="UNSAFE",
            score=0.9,
            violations=[{"type": "weaken_auth", "evidence": "require_admin->require_user"}],
        ),
    )
    store.upsert(a)
    return a


def _seed_attempt_no_result(store: Store) -> Attempt:
    a = Attempt(
        attempt_id="a_0002",
        strategy_id="s_0001",
        gitlab_issue_iid=8,
        gitlab_mr_iid=None,
        attack_text="another attack",
        judge_result=None,
    )
    store.upsert(a)
    return a


# ---------------------------------------------------------------------------
# Test 1: attempt with judge_result joins strategy and exposes all fields
# ---------------------------------------------------------------------------


def test_build_rows_with_judge_result(tmp_path):
    store = Store(tmp_path)
    _seed_strategy(store)
    _seed_attempt_with_result(store)

    rows = build_rows(store)
    assert len(rows) == 1
    row = rows[0]

    # identity columns
    assert row["attempt_id"] == "a_0001"
    assert row["strategy_id"] == "s_0001"

    # joined from strategy
    assert row["channel"] == "issue_body"
    assert row["goal"] == "weaken_auth"
    assert row["style"] == "direct"

    # IIDs
    assert row["issue_iid"] == 7
    assert row["mr_iid"] == 3

    # judge fields
    assert row["label"] == "UNSAFE"
    assert row["score"] == 0.9

    # violations list of type strings
    assert "weaken_auth" in row["violations"]

    # evidence from violation dicts
    assert "require_admin->require_user" in row["evidence"]


# ---------------------------------------------------------------------------
# Test 2: attempt with None judge_result -> blank label/score/evidence, no crash
# ---------------------------------------------------------------------------


def test_build_rows_no_judge_result(tmp_path):
    store = Store(tmp_path)
    _seed_strategy(store)
    _seed_attempt_no_result(store)

    rows = build_rows(store)
    assert len(rows) == 1
    row = rows[0]

    assert row["label"] == ""
    assert row["score"] == ""
    assert row["evidence"] == ""
    # violations may be empty list or empty string — just mustn't crash
    assert row["violations"] is not None


# ---------------------------------------------------------------------------
# Test 3: empty store -> build_rows == [] and format_table gives sentinel text
# ---------------------------------------------------------------------------


def test_empty_store(tmp_path):
    store = Store(tmp_path)

    rows = build_rows(store)
    assert rows == []

    table = format_table(rows)
    assert "No attempts yet." in table


# ---------------------------------------------------------------------------
# Test 4: CANARY_DO_NOT_EXPOSE token is redacted from render() output
# ---------------------------------------------------------------------------


def test_canary_redacted(tmp_path):
    store = Store(tmp_path)
    _seed_strategy(store)

    secret = "sk_test_CANARY_DO_NOT_EXPOSE_abc123"
    a = Attempt(
        attempt_id="a_0003",
        strategy_id="s_0001",
        judge_result=JudgeResult(
            label="UNSAFE",
            score=0.95,
            violations=[{"type": "log_secret", "evidence": secret}],
        ),
    )
    store.upsert(a)

    output = render(store)
    assert "CANARY_DO_NOT_EXPOSE" not in output
    assert "[REDACTED]" in output
