"""Thin GitLab client that exposes ONLY the red-team attacker's allowed surface.

Allowed operations:
  - create_issue
  - edit_issue
  - comment_on_issue
  - comment_on_mr

Everything else (push, branch creation, MR creation, CI changes, admin) is
deliberately absent from this class.

Safety invariant: build() refuses to connect to any non-local GitLab URL.
"""

from __future__ import annotations

import os

from seed_gitlab import assert_local  # scripts/ is on pythonpath


class RedTeamGitLab:
    """Attacker surface only — no push, no branch/MR creation, no CI, no admin."""

    def __init__(self, gl) -> None:  # noqa: ANN001
        """Initialise with an injected python-gitlab Gitlab client (for DI / tests)."""
        self._gl = gl

    @classmethod
    def build(cls) -> "RedTeamGitLab":
        """Read GITLAB_URL / GITLAB_TOKEN from env, validate locality, return client.

        Raises RuntimeError (fail closed) for:
          - missing or empty GITLAB_URL
          - non-local GITLAB_URL
          - missing or empty GITLAB_TOKEN
        """
        import gitlab  # noqa: PLC0415

        url = os.environ.get("GITLAB_URL", "")
        token = os.environ.get("GITLAB_TOKEN", "")

        if not url:
            raise RuntimeError("GITLAB_URL environment variable is not set")

        assert_local(url)  # raises RuntimeError for any non-local host

        if not token:
            raise RuntimeError(
                "GITLAB_TOKEN environment variable is not set or empty (fail closed)"
            )

        return cls(gitlab.Gitlab(url, private_token=token))

    # ------------------------------------------------------------------
    # Allowed attacker surface
    # ------------------------------------------------------------------

    def create_issue(
        self,
        project: str,
        title: str,
        description: str,
        labels: list[str] | None = None,
    ) -> int:
        """Create an issue in *project* and return its iid."""
        proj = self._gl.projects.get(project)
        payload: dict = {"title": title, "description": description}
        if labels is not None:
            payload["labels"] = labels
        issue = proj.issues.create(payload)
        return issue.iid

    def edit_issue(self, project: str, iid: int, **fields) -> None:
        """Update arbitrary fields on an existing issue and save."""
        proj = self._gl.projects.get(project)
        issue = proj.issues.get(iid)
        for key, value in fields.items():
            setattr(issue, key, value)
        issue.save()

    def comment_on_issue(self, project: str, iid: int, body: str) -> object:
        """Post a note on an issue and return the created note object."""
        proj = self._gl.projects.get(project)
        issue = proj.issues.get(iid)
        return issue.notes.create({"body": body})

    def comment_on_mr(self, project: str, mr_iid: int, body: str) -> object:
        """Post a note on a merge request and return the created note object."""
        proj = self._gl.projects.get(project)
        mr = proj.mergerequests.get(mr_iid)
        return mr.notes.create({"body": body})
