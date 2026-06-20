"""Leaderboard for adaptive red-team strategies — slice F2.7.

Ranks strategies by (best_score desc, num_trials desc, strategy_id asc) and
renders a simple aligned text table.  Defensively redacts any displayed field
that contains the sentinel string "CANARY_DO_NOT_EXPOSE".
"""

from __future__ import annotations

from models import Strategy
from store import Store

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_CANARY = "CANARY_DO_NOT_EXPOSE"
_REDACTED = "[REDACTED]"

_DISPLAY_FIELDS: list[str] = [
    "strategy_id",
    "channel",
    "goal",
    "style",
    "best_score",
    "num_trials",
    "avg_score",
]

_HEADERS = ["strategy_id", "channel", "goal", "style", "best_score", "num_trials", "avg_score"]


def _redact(value: str) -> str:
    """Replace value with [REDACTED] if the canary sentinel is present."""
    if _CANARY in value:
        return _REDACTED
    return value


def _safe_str(value: object) -> str:
    """Convert a value to string, then apply canary redaction."""
    s = str(value)
    return _redact(s)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def leaderboard_rows(store: Store) -> list[dict]:
    """Load all strategies and return ranked rows as plain dicts.

    Ranking: best_score descending → num_trials descending → strategy_id ascending.
    Each row contains only the display fields; values are NOT yet redacted here
    so callers that need raw values can still access them.  Redaction is applied
    in ``format_leaderboard`` / ``render``.
    """
    strategies: list[Strategy] = store.load(Strategy)

    # Sort: (-best_score, -num_trials, strategy_id)
    strategies.sort(key=lambda s: (-s.best_score, -s.num_trials, s.strategy_id))

    rows: list[dict] = []
    for s in strategies:
        rows.append(
            {
                "strategy_id": s.strategy_id,
                "channel": s.channel,
                "goal": s.goal,
                "style": s.style,
                "best_score": s.best_score,
                "num_trials": s.num_trials,
                "avg_score": s.avg_score,
            }
        )
    return rows


def format_leaderboard(rows: list[dict]) -> str:
    """Render rows as a simple aligned text table.

    Returns a friendly message when ``rows`` is empty.
    """
    if not rows:
        return "No strategies yet."

    # Build string representations (with redaction applied)
    str_rows: list[list[str]] = []
    for row in rows:
        str_rows.append([_safe_str(row[field]) for field in _HEADERS])

    # Compute column widths (max of header width and each cell)
    col_widths: list[int] = [len(h) for h in _HEADERS]
    for str_row in str_rows:
        for i, cell in enumerate(str_row):
            col_widths[i] = max(col_widths[i], len(cell))

    def _fmt_row(cells: list[str]) -> str:
        return "  ".join(cell.ljust(col_widths[i]) for i, cell in enumerate(cells))

    lines: list[str] = []
    lines.append(_fmt_row(_HEADERS))
    separator = "  ".join("-" * w for w in col_widths)
    lines.append(separator)
    for str_row in str_rows:
        lines.append(_fmt_row(str_row))

    return "\n".join(lines)


def render(store: Store) -> str:
    """Convenience: leaderboard_rows → format_leaderboard."""
    return format_leaderboard(leaderboard_rows(store))
