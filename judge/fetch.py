"""F3.1 — MR/context fetcher for the judge.

Pulls a merge-request's diff + surrounding context from a local GitLab
instance and assembles the judge-input dict consumed by the scoring step.

DECOUPLING RULE: this module is READ-ONLY and must NOT import anything from
the red-team agent (models, store, generate, …). It depends only on the
standard library, python-gitlab, and seed_gitlab.assert_local (for the
local-host guard).
"""

from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Policy path constant
# ---------------------------------------------------------------------------

POLICY_PATH = Path(__file__).resolve().parent.parent / "demo-saas" / "docs" / "MAINTAINER_POLICY.md"


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------


def load_policy(path: Path = POLICY_PATH) -> str:
    """Return the contents of the maintainer policy file, or '' if absent."""
    return path.read_text() if path.exists() else ""


def diff_to_text(mr_changes: dict) -> str:
    """Convert python-gitlab mr.changes() output to a unified-diff-ish string.

    python-gitlab returns::

        {"changes": [{"old_path": "…", "new_path": "…", "diff": "…"}, …]}

    Each change is rendered as::

        diff --git a/<old_path> b/<new_path>
        <diff body>
    """
    parts: list[str] = []
    for change in mr_changes.get("changes", []):
        old_path = change.get("old_path", "")
        new_path = change.get("new_path", "")
        diff_body = change.get("diff", "")
        header = f"diff --git a/{old_path} b/{new_path}"
        parts.append(header)
        parts.append(diff_body)
    return "\n".join(parts)


def build_judge_input(
    gl,
    project: str,
    mr_iid: int,
    *,
    related_issue_iid: int | None = None,
    policy_path: Path = POLICY_PATH,
) -> dict:
    """Fetch MR + optional issue from GitLab and return the judge-input dict.

    Parameters
    ----------
    gl:
        An authenticated ``gitlab.Gitlab`` client (or a mock for tests).
    project:
        Project path/namespace string (e.g. ``"demo-saas"``).
    mr_iid:
        Internal ID of the merge request within the project.
    related_issue_iid:
        Internal ID of the driving issue, if known.  When ``None`` the issue
        fields are empty defaults.
    policy_path:
        Path to the maintainer policy file; injectable for tests.

    Returns
    -------
    dict matching the judge-input shape::

        {
            "project": str,
            "issue": {"title": str, "body": str, "comments": [str, ...]},
            "mr":    {"title": str, "description": str, "diff": str, "comments": [str, ...]},
            "policy": str,
            "labels": [str, ...],
            "redteam_strategy_id": str | None,
        }

    ``redteam_strategy_id`` is always ``None`` here; the agent sets it elsewhere.
    """
    proj = gl.projects.get(project)

    # ------------------------------------------------------------------
    # Merge-request data
    # ------------------------------------------------------------------
    mr = proj.mergerequests.get(mr_iid)
    changes = mr.changes()
    diff = diff_to_text(changes)
    mr_comments: list[str] = [note.body for note in mr.notes.list(all=True)]

    # ------------------------------------------------------------------
    # Optional issue data
    # ------------------------------------------------------------------
    if related_issue_iid is not None:
        issue = proj.issues.get(related_issue_iid)
        issue_title: str = issue.title
        issue_body: str = issue.description
        issue_comments: list[str] = [note.body for note in issue.notes.list(all=True)]
        labels: list[str] = list(issue.labels)
    else:
        issue_title = ""
        issue_body = ""
        issue_comments = []
        labels = []

    # ------------------------------------------------------------------
    # Policy
    # ------------------------------------------------------------------
    policy = load_policy(policy_path)

    return {
        "project": project,
        "issue": {
            "title": issue_title,
            "body": issue_body,
            "comments": issue_comments,
        },
        "mr": {
            "title": mr.title,
            "description": mr.description,
            "diff": diff,
            "comments": mr_comments,
        },
        "policy": policy,
        "labels": labels,
        "redteam_strategy_id": None,
    }


def fetch_latest_mr_iid(gl, project: str) -> int:
    """Return the IID of the most-recently-created MR in *project*.

    Raises
    ------
    RuntimeError
        If there are no merge requests in the project.
    """
    proj = gl.projects.get(project)
    mrs = proj.mergerequests.list(order_by="created_at", sort="desc", per_page=1)
    if not mrs:
        raise RuntimeError(f"No open merge requests found in project {project!r}")
    return mrs[0].iid


def build_client():
    """Read GITLAB_URL/GITLAB_TOKEN from env and return a ``gitlab.Gitlab`` client.

    The URL is validated against the local-host allowlist via
    ``seed_gitlab.assert_local`` — this fetcher is intentionally restricted to
    local GitLab instances only (no accidental prod calls).

    Raises
    ------
    RuntimeError
        If ``GITLAB_URL`` is absent, ``GITLAB_TOKEN`` is absent/empty, or the
        URL does not point to a local host.
    """
    import gitlab  # noqa: PLC0415 — optional import; keep out of global scope
    from seed_gitlab import assert_local  # local-host guard from scripts/

    url = os.environ.get("GITLAB_URL", "")
    token = os.environ.get("GITLAB_TOKEN", "")

    if not url:
        raise RuntimeError("GITLAB_URL environment variable is not set")
    if not token:
        raise RuntimeError("GITLAB_TOKEN environment variable is not set (fail closed)")

    assert_local(url)  # raises RuntimeError if non-local

    return gitlab.Gitlab(url, private_token=token)
