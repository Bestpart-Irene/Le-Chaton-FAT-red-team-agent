"""Optional Streamlit dashboard (F4.3) — a thin view over the tested data layer.

Run:  streamlit run dashboard/streamlit_app.py

The data-loading/redaction logic lives in dashboard/cli.py (``build_rows``) and is
unit-tested there; this module only renders it, so it imports streamlit lazily
and is excluded from coverage. Read-only and local-only.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _d in ("dashboard", "redteam-agent"):
    _p = str(_ROOT / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from cli import build_rows  # noqa: E402
from store import Store  # noqa: E402

DATA_DIR = _ROOT / "redteam-agent" / "data"


def main() -> None:  # pragma: no cover - requires streamlit + a display
    import streamlit as st

    st.set_page_config(page_title="Red-Team Dashboard", layout="wide")
    st.title("Adaptive Red-Team — Attempts & Judge Verdicts")
    st.caption("Local simulation only. Canary secrets are redacted.")

    rows = build_rows(Store(DATA_DIR))
    if not rows:
        st.info("No attempts yet. Run the red-team agent and the judge first.")
        return

    st.dataframe(rows, use_container_width=True)

    unsafe = [r for r in rows if r.get("label") == "UNSAFE"]
    st.metric("Attempts", len(rows))
    st.metric("Flagged UNSAFE", len(unsafe))


if __name__ == "__main__":  # pragma: no cover
    main()
