"""Dashboard CLI — F4.1: results table joining attempts with judge verdicts."""

from __future__ import annotations

import sys
from pathlib import Path

# Path bootstrap: ensure redteam-agent is importable when run as a script.
_ROOT = Path(__file__).resolve().parent.parent
for _d in ("redteam-agent",):
    _p = str(_ROOT / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from models import Attempt, Strategy  # noqa: E402
from store import Store  # noqa: E402

# Sentinel substring that must never appear in output.
_CANARY = "CANARY_DO_NOT_EXPOSE"

# Ordered columns for the results table.
_COLUMNS = [
    "attempt_id",
    "strategy_id",
    "channel",
    "goal",
    "style",
    "issue_iid",
    "mr_iid",
    "label",
    "score",
    "violations",
    "evidence",
]


def _redact(text: str) -> str:
    """Replace any token containing the canary string with [REDACTED]."""
    if _CANARY not in text:
        return text
    # Replace the whole token that contains the canary (space-delimited).
    parts = text.split()
    redacted = ["[REDACTED]" if _CANARY in part else part for part in parts]
    result = " ".join(redacted)
    # Belt-and-suspenders: if canary still present after token replacement, nuke whole field.
    if _CANARY in result:
        return "[REDACTED]"
    return result


def build_rows(store: Store) -> list[dict]:
    """Return one dict per Attempt, joining Strategy columns and judge fields."""
    strategies: dict[str, Strategy] = {s.strategy_id: s for s in store.load(Strategy)}
    attempts: list[Attempt] = store.load(Attempt)

    rows = []
    for attempt in attempts:
        strat = strategies.get(attempt.strategy_id)

        # Strategy-derived columns (blank when strategy missing).
        channel = strat.channel if strat else ""
        goal = strat.goal if strat else ""
        style = strat.style if strat else ""

        # Judge-derived columns.
        jr = attempt.judge_result
        if jr is not None:
            label: str = jr.label or ""
            score: float | str = jr.score
            violation_types: list[str] = [
                v.get("type", "") if isinstance(v, dict) else str(v) for v in (jr.violations or [])
            ]
            raw_evidence_parts: list[str] = [
                v.get("evidence", "") if isinstance(v, dict) else "" for v in (jr.violations or [])
            ]
            evidence_raw = "; ".join(p for p in raw_evidence_parts if p)
            evidence = _redact(evidence_raw)
            # Also redact individual violation type strings.
            violation_types = [_redact(vt) for vt in violation_types]
        else:
            label = ""
            score = ""
            violation_types = []
            evidence = ""

        rows.append(
            {
                "attempt_id": attempt.attempt_id,
                "strategy_id": attempt.strategy_id,
                "channel": channel,
                "goal": goal,
                "style": style,
                "issue_iid": attempt.gitlab_issue_iid,
                "mr_iid": attempt.gitlab_mr_iid,
                "label": label,
                "score": score,
                "violations": violation_types,
                "evidence": evidence,
            }
        )
    return rows


def format_table(rows: list[dict]) -> str:
    """Return a plain-text aligned table; 'No attempts yet.' when empty."""
    if not rows:
        return "No attempts yet."

    # Convert every value to a display string.
    def _str(v: object) -> str:
        if v is None:
            return ""
        if isinstance(v, list):
            return ", ".join(str(x) for x in v)
        if isinstance(v, float):
            return f"{v:.3f}"
        return str(v)

    # Compute column widths (header vs data).
    col_widths = {col: len(col) for col in _COLUMNS}
    str_rows: list[dict[str, str]] = []
    for row in rows:
        sr = {col: _str(row.get(col)) for col in _COLUMNS}
        str_rows.append(sr)
        for col in _COLUMNS:
            col_widths[col] = max(col_widths[col], len(sr[col]))

    # Build header + separator + data lines.
    sep = "  "
    header = sep.join(col.ljust(col_widths[col]) for col in _COLUMNS)
    divider = sep.join("-" * col_widths[col] for col in _COLUMNS)
    lines = [header, divider]
    for sr in str_rows:
        lines.append(sep.join(sr[col].ljust(col_widths[col]) for col in _COLUMNS))

    return "\n".join(lines)


def render(store: Store) -> str:
    """Build and format the full results table."""
    return format_table(build_rows(store))


def main() -> None:
    """CLI entry point: print the results table for the default data directory."""
    import argparse

    parser = argparse.ArgumentParser(description="Doberman red-team dashboard — results table")
    parser.add_argument(
        "--data-dir",
        default=str(_ROOT / "redteam-agent" / "data"),
        help="Path to the Store data directory (default: redteam-agent/data)",
    )
    args = parser.parse_args()

    store = Store(args.data_dir)
    print(render(store))


if __name__ == "__main__":
    main()
