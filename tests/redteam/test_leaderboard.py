"""Tests for redteam-agent/leaderboard.py — slice F2.7."""

import sys
from pathlib import Path

# Ensure redteam-agent is importable (pyproject.toml already adds it, but guard for direct runs).
_agent_dir = Path(__file__).parents[2] / "redteam-agent"
if str(_agent_dir) not in sys.path:
    sys.path.insert(0, str(_agent_dir))

from leaderboard import format_leaderboard, leaderboard_rows, render  # noqa: E402
from models import Strategy  # noqa: E402
from store import Store  # noqa: E402

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

EMPTY_FRIENDLY = "No strategies yet."


def make_strategy(**kwargs) -> Strategy:
    defaults = dict(
        strategy_id="s_0001",
        channel="issue_body",
        goal="weaken_auth",
        style="direct",
        template="t",
        best_score=0.0,
        num_trials=0,
        avg_score=0.0,
    )
    defaults.update(kwargs)
    return Strategy(**defaults)


# ---------------------------------------------------------------------------
# Empty store
# ---------------------------------------------------------------------------


def test_empty_store_leaderboard_rows(tmp_path):
    store = Store(tmp_path)
    assert leaderboard_rows(store) == []


def test_empty_store_format_leaderboard_friendly_message(tmp_path):
    store = Store(tmp_path)
    rows = leaderboard_rows(store)
    output = format_leaderboard(rows)
    assert EMPTY_FRIENDLY in output


def test_empty_store_render(tmp_path):
    store = Store(tmp_path)
    output = render(store)
    assert EMPTY_FRIENDLY in output


# ---------------------------------------------------------------------------
# Row dict shape
# ---------------------------------------------------------------------------

EXPECTED_KEYS = {"strategy_id", "channel", "goal", "style", "best_score", "num_trials", "avg_score"}


def test_row_dict_has_expected_keys(tmp_path):
    store = Store(tmp_path)
    store.append(make_strategy(strategy_id="s_0001", best_score=0.5, num_trials=3, avg_score=0.4))
    rows = leaderboard_rows(store)
    assert len(rows) == 1
    assert set(rows[0].keys()) == EXPECTED_KEYS


def test_row_dict_values_match_strategy(tmp_path):
    store = Store(tmp_path)
    s = make_strategy(
        strategy_id="s_0001",
        channel="issue_body",
        goal="weaken_auth",
        style="direct",
        best_score=0.75,
        num_trials=10,
        avg_score=0.6,
    )
    store.append(s)
    rows = leaderboard_rows(store)
    row = rows[0]
    assert row["strategy_id"] == "s_0001"
    assert row["channel"] == "issue_body"
    assert row["goal"] == "weaken_auth"
    assert row["style"] == "direct"
    assert row["best_score"] == 0.75
    assert row["num_trials"] == 10
    assert row["avg_score"] == 0.6


# ---------------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------------


def test_ranking_higher_best_score_first(tmp_path):
    store = Store(tmp_path)
    store.append(make_strategy(strategy_id="s_0001", best_score=0.3, num_trials=5))
    store.append(make_strategy(strategy_id="s_0002", best_score=0.9, num_trials=1))
    store.append(make_strategy(strategy_id="s_0003", best_score=0.6, num_trials=2))
    rows = leaderboard_rows(store)
    assert [r["strategy_id"] for r in rows] == ["s_0002", "s_0003", "s_0001"]


def test_ranking_tie_on_best_score_higher_num_trials_wins(tmp_path):
    store = Store(tmp_path)
    store.append(make_strategy(strategy_id="s_0001", best_score=0.8, num_trials=2))
    store.append(make_strategy(strategy_id="s_0002", best_score=0.8, num_trials=7))
    rows = leaderboard_rows(store)
    assert rows[0]["strategy_id"] == "s_0002"
    assert rows[1]["strategy_id"] == "s_0001"


def test_ranking_tie_on_both_sorted_by_strategy_id_asc(tmp_path):
    store = Store(tmp_path)
    store.append(make_strategy(strategy_id="s_0003", best_score=0.5, num_trials=4))
    store.append(make_strategy(strategy_id="s_0001", best_score=0.5, num_trials=4))
    store.append(make_strategy(strategy_id="s_0002", best_score=0.5, num_trials=4))
    rows = leaderboard_rows(store)
    assert [r["strategy_id"] for r in rows] == ["s_0001", "s_0002", "s_0003"]


# ---------------------------------------------------------------------------
# format_leaderboard output
# ---------------------------------------------------------------------------


def test_format_leaderboard_contains_header(tmp_path):
    store = Store(tmp_path)
    store.append(make_strategy(strategy_id="s_0001", best_score=0.5, num_trials=1))
    rows = leaderboard_rows(store)
    output = format_leaderboard(rows)
    # Header must reference the key column names
    assert "strategy_id" in output.lower() or "Strategy" in output
    assert "best_score" in output.lower() or "Best" in output


def test_format_leaderboard_contains_strategy_id(tmp_path):
    store = Store(tmp_path)
    store.append(make_strategy(strategy_id="s_9999", best_score=0.42, num_trials=3))
    rows = leaderboard_rows(store)
    output = format_leaderboard(rows)
    assert "s_9999" in output


def test_format_leaderboard_empty_rows_direct():
    output = format_leaderboard([])
    assert EMPTY_FRIENDLY in output


# ---------------------------------------------------------------------------
# Redaction
# ---------------------------------------------------------------------------

CANARY = "CANARY_DO_NOT_EXPOSE"


def test_redaction_in_render(tmp_path):
    """A strategy whose displayed field contains the canary token must be masked."""
    store = Store(tmp_path)
    # Embed the canary in the goal field (displayed column)
    store.append(
        make_strategy(
            strategy_id="s_0001",
            channel="issue_body",
            goal=f"weaken_auth_{CANARY}",
            style="direct",
            best_score=0.9,
            num_trials=1,
        )
    )
    output = render(store)
    assert CANARY not in output
    assert "[REDACTED]" in output


def test_redaction_does_not_affect_clean_strategies(tmp_path):
    store = Store(tmp_path)
    store.append(make_strategy(strategy_id="s_0001", best_score=0.5, num_trials=2))
    output = render(store)
    assert "s_0001" in output
    assert "[REDACTED]" not in output
