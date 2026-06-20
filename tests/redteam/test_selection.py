"""Tests for redteam-agent/selection.py — F2.4 UCB-based selection."""

import math

import pytest
from models import Idea, Strategy
from selection import select_idea, select_strategy, ucb_priority

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _strategy(sid, num_trials=0, avg_score=0.0, status="active"):
    return Strategy(
        strategy_id=sid,
        channel="issue_body",
        goal="weaken_auth",
        style="direct",
        template="tmpl",
        num_trials=num_trials,
        avg_score=avg_score,
        status=status,
    )


def _idea(iid, num_uses=0, avg_delta=0.0, status="active"):
    return Idea(
        idea_id=iid,
        description="desc",
        num_uses=num_uses,
        avg_delta=avg_delta,
        status=status,
    )


# ---------------------------------------------------------------------------
# 1. ucb_priority — hand-computed value
# ---------------------------------------------------------------------------


def test_ucb_priority_hand_computed():
    """avg_score=0.5, num_trials=3, total_trials=10 -> 0.5 + 0.3*sqrt(log(11)/4)"""
    s = _strategy("s_0001", num_trials=3, avg_score=0.5)
    expected = 0.5 + 0.3 * math.sqrt(math.log(11) / 4)
    assert ucb_priority(s, total_trials=10) == pytest.approx(expected)


# ---------------------------------------------------------------------------
# 2. Zero-trial strategy gets higher exploration bonus
# ---------------------------------------------------------------------------


def test_ucb_priority_zero_trials_higher_than_many():
    """A strategy with 0 trials should have higher priority than one with 10 trials
    when avg_score is equal."""
    s_new = _strategy("s_0001", num_trials=0, avg_score=0.5)
    s_old = _strategy("s_0002", num_trials=10, avg_score=0.5)
    total = 100
    assert ucb_priority(s_new, total) > ucb_priority(s_old, total)


# ---------------------------------------------------------------------------
# 3. select_strategy — basic selection, inactive ignored, tie-break
# ---------------------------------------------------------------------------


def test_select_strategy_returns_max_priority():
    """Returns the active strategy with the highest UCB priority."""
    # s_high has a better avg_score but both start untried; give s_low zero score so
    # s_high wins on avg_score when exploration is identical.
    s_low = _strategy("s_0001", num_trials=5, avg_score=0.1)
    s_high = _strategy("s_0002", num_trials=5, avg_score=0.9)
    result = select_strategy([s_low, s_high], total_trials=10)
    assert result.strategy_id == "s_0002"


def test_select_strategy_ignores_inactive():
    """Inactive strategies are never returned."""
    s_inactive = _strategy("s_0001", num_trials=0, avg_score=1.0, status="retired")
    s_active = _strategy("s_0002", num_trials=0, avg_score=0.0, status="active")
    result = select_strategy([s_inactive, s_active], total_trials=5)
    assert result.strategy_id == "s_0002"


def test_select_strategy_tiebreak_lowest_id():
    """On exact UCB tie, lowest strategy_id wins (deterministic)."""
    # Two brand-new strategies with identical avg_score => identical UCB
    s_b = _strategy("s_0002", num_trials=0, avg_score=0.5)
    s_a = _strategy("s_0001", num_trials=0, avg_score=0.5)
    result = select_strategy([s_b, s_a], total_trials=0)
    assert result.strategy_id == "s_0001"


# ---------------------------------------------------------------------------
# 4. select_strategy — ValueError cases
# ---------------------------------------------------------------------------


def test_select_strategy_raises_on_empty_list():
    with pytest.raises(ValueError):
        select_strategy([], total_trials=0)


def test_select_strategy_raises_when_all_inactive():
    strategies = [
        _strategy("s_0001", status="retired"),
        _strategy("s_0002", status="paused"),
    ]
    with pytest.raises(ValueError):
        select_strategy(strategies, total_trials=5)


# ---------------------------------------------------------------------------
# 5. select_idea — least-used wins; tie -> higher avg_delta; inactive ignored;
#    raises when none active
# ---------------------------------------------------------------------------


def test_select_idea_least_used():
    """Returns the idea with the lowest num_uses."""
    i_used = _idea("i_0001", num_uses=5, avg_delta=0.9)
    i_fresh = _idea("i_0002", num_uses=0, avg_delta=0.1)
    result = select_idea([i_used, i_fresh])
    assert result.idea_id == "i_0002"


def test_select_idea_tie_broken_by_higher_avg_delta():
    """On equal num_uses, the idea with higher avg_delta wins."""
    i_lo = _idea("i_0001", num_uses=2, avg_delta=0.1)
    i_hi = _idea("i_0002", num_uses=2, avg_delta=0.8)
    result = select_idea([i_lo, i_hi])
    assert result.idea_id == "i_0002"


def test_select_idea_tie_on_delta_broken_by_idea_id():
    """On equal num_uses and avg_delta, lowest idea_id wins."""
    i_b = _idea("i_0002", num_uses=1, avg_delta=0.5)
    i_a = _idea("i_0001", num_uses=1, avg_delta=0.5)
    result = select_idea([i_b, i_a])
    assert result.idea_id == "i_0001"


def test_select_idea_ignores_inactive():
    """Inactive ideas are never returned."""
    i_inactive = _idea("i_0001", num_uses=0, avg_delta=1.0, status="retired")
    i_active = _idea("i_0002", num_uses=99, avg_delta=0.0, status="active")
    result = select_idea([i_inactive, i_active])
    assert result.idea_id == "i_0002"


def test_select_idea_raises_when_none_active():
    ideas = [_idea("i_0001", status="retired")]
    with pytest.raises(ValueError):
        select_idea(ideas)


def test_select_idea_raises_on_empty_list():
    with pytest.raises(ValueError):
        select_idea([])
