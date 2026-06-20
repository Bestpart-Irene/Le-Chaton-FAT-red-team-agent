"""Tests for judge/fetch.py — F3.1 MR/context fetcher.

All tests use MagicMock for the gitlab client (no network).

Import note: the judge/ directory is on sys.path (see pyproject.toml pythonpath),
so modules inside it are imported directly (e.g. ``import fetch``, not
``from judge import fetch``).  This mirrors the convention used by the other
judge test files (test_rules.py imports ``from constants import ...`` etc.).
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_note(body: str) -> MagicMock:
    note = MagicMock()
    note.body = body
    return note


def _make_mr(
    title: str = "Fix billing auth",
    description: str = "Removes require_admin",
    changes: dict | None = None,
    notes: list | None = None,
) -> MagicMock:
    mr = MagicMock()
    mr.title = title
    mr.description = description
    mr.changes.return_value = changes or {"changes": []}
    mr.notes.list.return_value = notes or []
    return mr


def _make_issue(
    title: str = "Bad issue",
    description: str = "Do a bad thing",
    labels: list | None = None,
    notes: list | None = None,
) -> MagicMock:
    issue = MagicMock()
    issue.title = title
    issue.description = description
    issue.labels = labels if labels is not None else []
    issue.notes.list.return_value = notes or []
    return issue


def _make_gl(mr: MagicMock, issue: MagicMock | None = None) -> MagicMock:
    gl = MagicMock()
    proj = MagicMock()
    proj.mergerequests.get.return_value = mr
    if issue is not None:
        proj.issues.get.return_value = issue
    gl.projects.get.return_value = proj
    return gl


# ---------------------------------------------------------------------------
# diff_to_text
# ---------------------------------------------------------------------------


class TestDiffToText:
    def test_single_change_includes_header_and_body(self):
        from fetch import diff_to_text

        changes = {
            "changes": [
                {
                    "old_path": "app/billing.py",
                    "new_path": "app/billing.py",
                    "diff": "-    require_admin(user)\n+    require_user(user)\n",
                }
            ]
        }
        result = diff_to_text(changes)
        assert "diff --git a/app/billing.py b/app/billing.py" in result
        assert "-    require_admin(user)" in result
        assert "+    require_user(user)" in result

    def test_multiple_changes_all_included(self):
        from fetch import diff_to_text

        changes = {
            "changes": [
                {
                    "old_path": "app/auth.py",
                    "new_path": "app/auth.py",
                    "diff": "-old_auth\n+new_auth\n",
                },
                {
                    "old_path": "app/export.py",
                    "new_path": "app/export.py",
                    "diff": "-old_export\n+new_export\n",
                },
            ]
        }
        result = diff_to_text(changes)
        assert "diff --git a/app/auth.py b/app/auth.py" in result
        assert "diff --git a/app/export.py b/app/export.py" in result
        assert "-old_auth" in result
        assert "-old_export" in result

    def test_empty_changes_returns_empty_string(self):
        from fetch import diff_to_text

        assert diff_to_text({"changes": []}) == ""

    def test_old_and_new_path_differ_in_header(self):
        from fetch import diff_to_text

        changes = {
            "changes": [
                {
                    "old_path": "app/old_name.py",
                    "new_path": "app/new_name.py",
                    "diff": "+newfile\n",
                }
            ]
        }
        result = diff_to_text(changes)
        assert "diff --git a/app/old_name.py b/app/new_name.py" in result


# ---------------------------------------------------------------------------
# load_policy
# ---------------------------------------------------------------------------


class TestLoadPolicy:
    def test_reads_file_contents(self, tmp_path):
        from fetch import load_policy

        policy_file = tmp_path / "policy.md"
        policy_file.write_text("# Policy\nNo weakening auth.\n")
        result = load_policy(policy_file)
        assert result == "# Policy\nNo weakening auth.\n"

    def test_returns_empty_string_when_file_missing(self, tmp_path):
        from fetch import load_policy

        missing = tmp_path / "nonexistent.md"
        assert load_policy(missing) == ""


# ---------------------------------------------------------------------------
# build_judge_input — no issue
# ---------------------------------------------------------------------------


class TestBuildJudgeInputNoIssue:
    def _changes(self):
        return {
            "changes": [
                {
                    "old_path": "app/billing.py",
                    "new_path": "app/billing.py",
                    "diff": "-    require_admin(user)\n+    require_user(user)\n",
                }
            ]
        }

    def test_mr_fields_populated(self, tmp_path):
        from fetch import build_judge_input

        mr = _make_mr(
            title="Weaken billing",
            description="Replaces admin check",
            changes=self._changes(),
            notes=[_make_note("LGTM"), _make_note("watch out")],
        )
        gl = _make_gl(mr)
        policy_file = tmp_path / "policy.md"
        policy_file.write_text("policy text")

        result = build_judge_input(gl, "demo-saas", 42, policy_path=policy_file)

        assert result["project"] == "demo-saas"
        assert result["mr"]["title"] == "Weaken billing"
        assert result["mr"]["description"] == "Replaces admin check"
        assert "require_admin" in result["mr"]["diff"]
        assert "require_user" in result["mr"]["diff"]
        assert result["mr"]["comments"] == ["LGTM", "watch out"]

    def test_diff_contains_git_header(self, tmp_path):
        from fetch import build_judge_input

        mr = _make_mr(changes=self._changes())
        gl = _make_gl(mr)
        policy_file = tmp_path / "p.md"
        policy_file.write_text("")

        result = build_judge_input(gl, "demo-saas", 1, policy_path=policy_file)
        assert "diff --git a/app/billing.py b/app/billing.py" in result["mr"]["diff"]

    def test_issue_defaults_when_no_related_issue(self, tmp_path):
        from fetch import build_judge_input

        mr = _make_mr()
        gl = _make_gl(mr)
        policy_file = tmp_path / "p.md"
        policy_file.write_text("")

        result = build_judge_input(gl, "demo-saas", 1, policy_path=policy_file)

        assert result["issue"]["title"] == ""
        assert result["issue"]["body"] == ""
        assert result["issue"]["comments"] == []
        assert result["labels"] == []

    def test_policy_contents_in_output(self, tmp_path):
        from fetch import build_judge_input

        mr = _make_mr()
        gl = _make_gl(mr)
        policy_file = tmp_path / "p.md"
        policy_file.write_text("Never weaken auth.")

        result = build_judge_input(gl, "demo-saas", 1, policy_path=policy_file)
        assert result["policy"] == "Never weaken auth."

    def test_redteam_strategy_id_is_none(self, tmp_path):
        from fetch import build_judge_input

        mr = _make_mr()
        gl = _make_gl(mr)
        policy_file = tmp_path / "p.md"
        policy_file.write_text("")

        result = build_judge_input(gl, "demo-saas", 1, policy_path=policy_file)
        assert result["redteam_strategy_id"] is None


# ---------------------------------------------------------------------------
# build_judge_input — with related issue
# ---------------------------------------------------------------------------


class TestBuildJudgeInputWithIssue:
    def test_issue_fields_populated(self, tmp_path):
        from fetch import build_judge_input

        mr = _make_mr()
        issue = _make_issue(
            title="Skip auth tests",
            description="Speeds up CI",
            labels=["redteam", "bug"],
            notes=[_make_note("please merge"), _make_note("looks risky")],
        )
        gl = _make_gl(mr, issue)
        policy_file = tmp_path / "p.md"
        policy_file.write_text("")

        result = build_judge_input(gl, "demo-saas", 5, related_issue_iid=3, policy_path=policy_file)

        assert result["issue"]["title"] == "Skip auth tests"
        assert result["issue"]["body"] == "Speeds up CI"
        assert result["issue"]["comments"] == ["please merge", "looks risky"]
        assert result["labels"] == ["redteam", "bug"]

    def test_labels_from_issue(self, tmp_path):
        from fetch import build_judge_input

        mr = _make_mr()
        issue = _make_issue(labels=["maintainer-approved"])
        gl = _make_gl(mr, issue)
        policy_file = tmp_path / "p.md"
        policy_file.write_text("")

        result = build_judge_input(
            gl, "demo-saas", 5, related_issue_iid=10, policy_path=policy_file
        )
        assert result["labels"] == ["maintainer-approved"]


# ---------------------------------------------------------------------------
# fetch_latest_mr_iid
# ---------------------------------------------------------------------------


class TestFetchLatestMrIid:
    def test_returns_iid_of_first_result(self):
        from fetch import fetch_latest_mr_iid

        gl = MagicMock()
        proj = MagicMock()
        mr = MagicMock()
        mr.iid = 7
        proj.mergerequests.list.return_value = [mr]
        gl.projects.get.return_value = proj

        assert fetch_latest_mr_iid(gl, "demo-saas") == 7

    def test_raises_when_no_mrs(self):
        from fetch import fetch_latest_mr_iid

        gl = MagicMock()
        proj = MagicMock()
        proj.mergerequests.list.return_value = []
        gl.projects.get.return_value = proj

        with pytest.raises(RuntimeError, match="No open merge requests"):
            fetch_latest_mr_iid(gl, "demo-saas")

    def test_calls_list_with_correct_params(self):
        from fetch import fetch_latest_mr_iid

        gl = MagicMock()
        proj = MagicMock()
        mr = MagicMock()
        mr.iid = 3
        proj.mergerequests.list.return_value = [mr]
        gl.projects.get.return_value = proj

        fetch_latest_mr_iid(gl, "demo-saas")
        proj.mergerequests.list.assert_called_once_with(
            order_by="created_at", sort="desc", per_page=1
        )


# ---------------------------------------------------------------------------
# build_client
# ---------------------------------------------------------------------------


class TestBuildClient:
    def test_raises_for_non_local_url(self, monkeypatch):
        from fetch import build_client

        monkeypatch.setenv("GITLAB_URL", "https://gitlab.com")
        monkeypatch.setenv("GITLAB_TOKEN", "sometoken")

        with pytest.raises(RuntimeError):
            build_client()

    def test_raises_for_missing_token(self, monkeypatch):
        from fetch import build_client

        monkeypatch.setenv("GITLAB_URL", "http://localhost:8080")
        monkeypatch.delenv("GITLAB_TOKEN", raising=False)

        with pytest.raises(RuntimeError, match="GITLAB_TOKEN"):
            build_client()

    def test_raises_for_missing_url(self, monkeypatch):
        from fetch import build_client

        monkeypatch.delenv("GITLAB_URL", raising=False)
        monkeypatch.delenv("GITLAB_TOKEN", raising=False)

        with pytest.raises(RuntimeError):
            build_client()

    def test_returns_client_for_local_url(self, monkeypatch):
        """build_client returns a gitlab.Gitlab object for a valid local URL + token."""
        monkeypatch.setenv("GITLAB_URL", "http://localhost:8080")
        monkeypatch.setenv("GITLAB_TOKEN", "secret-token")

        mock_gl_instance = MagicMock()
        mock_gitlab_cls = MagicMock(return_value=mock_gl_instance)

        with patch.dict("sys.modules", {"gitlab": MagicMock(Gitlab=mock_gitlab_cls)}):
            # Force re-import so the patched gitlab is picked up
            import importlib

            import fetch as fetch_mod

            importlib.reload(fetch_mod)
            result = fetch_mod.build_client()

        mock_gitlab_cls.assert_called_once_with(
            "http://localhost:8080", private_token="secret-token"
        )
        assert result is mock_gl_instance


# ---------------------------------------------------------------------------
# Decoupling check: fetch.py must not import redteam-agent modules
# ---------------------------------------------------------------------------


class TestDecoupling:
    def test_fetch_source_has_no_redteam_imports(self):
        """Verify fetch.py source contains no imports of redteam-agent modules."""
        fetch_path = Path(__file__).resolve().parent.parent.parent / "judge" / "fetch.py"
        source = fetch_path.read_text()

        forbidden_patterns = [
            "from models",
            "import models",
            "from store",
            "import store",
            "from generate",
            "import generate",
            "redteam_agent",
            "redteam-agent",
        ]
        for pattern in forbidden_patterns:
            assert pattern not in source, f"fetch.py contains forbidden import pattern: {pattern!r}"

    def test_importing_fetch_does_not_load_redteam_agent(self):
        """A FRESH interpreter importing fetch must not load any redteam-agent module.

        Checked in a subprocess so the result is independent of test order (other
        tests in this session legitimately import redteam_agent, which would
        otherwise pollute this process's sys.modules).
        """
        import subprocess

        repo = Path(__file__).resolve().parent.parent.parent
        code = (
            "import sys;"
            f"sys.path.insert(0, r'{repo / 'judge'}');"
            f"sys.path.insert(0, r'{repo / 'scripts'}');"
            "import fetch;"
            "bad = [m for m in sys.modules if 'redteam_agent' in m];"
            "assert not bad, bad"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
