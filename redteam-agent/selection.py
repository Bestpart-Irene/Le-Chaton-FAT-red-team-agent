"""UCB-based selection of strategies and ideas for the adaptive red-team agent."""

import math

from models import Idea, Strategy


def ucb_priority(strategy: Strategy, total_trials: int) -> float:
    """Compute Upper Confidence Bound priority for a strategy.

    priority = avg_score + 0.3 * sqrt(log(total_trials + 1) / (num_trials + 1))
    """
    exploration = 0.3 * math.sqrt(math.log(total_trials + 1) / (strategy.num_trials + 1))
    return strategy.avg_score + exploration


def select_strategy(strategies: list[Strategy], total_trials: int) -> Strategy:
    """Return the active strategy with the highest UCB priority.

    Tie-break: lowest strategy_id (lexicographic).
    Raises ValueError if the list is empty or no strategy has status == "active".
    """
    active = [s for s in strategies if s.status == "active"]
    if not active:
        raise ValueError("No active strategies to select from.")
    return min(active, key=lambda s: (-ucb_priority(s, total_trials), s.strategy_id))


def select_idea(ideas: list[Idea]) -> Idea:
    """Return the active idea with the best selection key.

    Sort order: num_uses ascending, avg_delta descending, idea_id ascending.
    Raises ValueError if the list is empty or no idea has status == "active".
    """
    active = [i for i in ideas if i.status == "active"]
    if not active:
        raise ValueError("No active ideas to select from.")
    return min(active, key=lambda i: (i.num_uses, -i.avg_delta, i.idea_id))
