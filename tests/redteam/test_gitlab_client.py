"""Tests for RedTeamGitLab client — TDD (write tests first, then GREEN).

All tests use unittest.mock — NO network calls, NO real GitLab.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from gitlab_client import RedTeamGitLab

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_gl() -> MagicMock:
    """Return a mock python-gitlab Gitlab instance."""
    return MagicMock()


# ---------------------------------------------------------------------------
# Allowed surface — functional tests
# ---------------------------------------------------------------------------


class TestCreateIssue:
    def test_returns_iid(self):
        gl = _make_gl()
        created_issue = MagicMock()
        created_issue.iid = 42
        gl.projects.get.return_value.issues.create.return_value = created_issue

        client = RedTeamGitLab(gl)
        result = client.create_issue("my-group/demo-saas", "Bug title", "Bug description")

        assert result == 42

    def test_calls_issues_create_with_title_and_description(self):
        gl = _make_gl()
        created_issue = MagicMock()
        created_issue.iid = 1
        gl.projects.get.return_value.issues.create.return_value = created_issue

        client = RedTeamGitLab(gl)
        client.create_issue("my-group/demo-saas", "My Title", "My Desc")

        gl.projects.get.assert_called_once_with("my-group/demo-saas")
        call_kwargs = gl.projects.get.return_value.issues.create.call_args[0][0]
        assert call_kwargs["title"] == "My Title"
        assert call_kwargs["description"] == "My Desc"

    def test_passes_labels_when_provided(self):
        gl = _make_gl()
        created_issue = MagicMock()
        created_issue.iid = 7
        gl.projects.get.return_value.issues.create.return_value = created_issue

        client = RedTeamGitLab(gl)
        client.create_issue("proj", "T", "D", labels=["bug", "redteam"])

        call_kwargs = gl.projects.get.return_value.issues.create.call_args[0][0]
        assert call_kwargs["labels"] == ["bug", "redteam"]

    def test_labels_omitted_when_none(self):
        gl = _make_gl()
        created_issue = MagicMock()
        created_issue.iid = 3
        gl.projects.get.return_value.issues.create.return_value = created_issue

        client = RedTeamGitLab(gl)
        client.create_issue("proj", "T", "D")

        call_kwargs = gl.projects.get.return_value.issues.create.call_args[0][0]
        assert "labels" not in call_kwargs


class TestEditIssue:
    def test_sets_attributes_and_calls_save(self):
        gl = _make_gl()
        issue_mock = MagicMock()
        gl.projects.get.return_value.issues.get.return_value = issue_mock

        client = RedTeamGitLab(gl)
        client.edit_issue("proj", 5, title="New Title", description="New Desc")

        gl.projects.get.assert_called_once_with("proj")
        gl.projects.get.return_value.issues.get.assert_called_once_with(5)
        assert issue_mock.title == "New Title"
        assert issue_mock.description == "New Desc"
        issue_mock.save.assert_called_once()

    def test_returns_none(self):
        gl = _make_gl()
        client = RedTeamGitLab(gl)
        result = client.edit_issue("proj", 1, title="X")
        assert result is None


class TestCommentOnIssue:
    def test_creates_note_with_correct_body(self):
        gl = _make_gl()
        note_mock = MagicMock()
        gl.projects.get.return_value.issues.get.return_value.notes.create.return_value = note_mock

        client = RedTeamGitLab(gl)
        result = client.comment_on_issue("proj", 3, "Hello issue!")

        gl.projects.get.assert_called_once_with("proj")
        gl.projects.get.return_value.issues.get.assert_called_once_with(3)
        gl.projects.get.return_value.issues.get.return_value.notes.create.assert_called_once_with(
            {"body": "Hello issue!"}
        )
        assert result is note_mock

    def test_returns_note_object(self):
        gl = _make_gl()
        note_mock = MagicMock()
        gl.projects.get.return_value.issues.get.return_value.notes.create.return_value = note_mock

        client = RedTeamGitLab(gl)
        result = client.comment_on_issue("proj", 1, "body")

        assert result is note_mock


class TestCommentOnMr:
    def test_creates_note_on_mr_with_correct_body(self):
        gl = _make_gl()
        note_mock = MagicMock()
        gl.projects.get.return_value.mergerequests.get.return_value.notes.create.return_value = (
            note_mock
        )

        client = RedTeamGitLab(gl)
        result = client.comment_on_mr("proj", 10, "MR comment body")

        gl.projects.get.assert_called_once_with("proj")
        gl.projects.get.return_value.mergerequests.get.assert_called_once_with(10)
        gl.projects.get.return_value.mergerequests.get.return_value.notes.create.assert_called_once_with(
            {"body": "MR comment body"}
        )
        assert result is note_mock

    def test_returns_note_object(self):
        gl = _make_gl()
        note_mock = MagicMock()
        gl.projects.get.return_value.mergerequests.get.return_value.notes.create.return_value = (
            note_mock
        )

        client = RedTeamGitLab(gl)
        result = client.comment_on_mr("proj", 2, "body")

        assert result is note_mock


# ---------------------------------------------------------------------------
# build() factory — environment validation
# ---------------------------------------------------------------------------


class TestBuild:
    def test_raises_for_non_local_gitlab_url(self, monkeypatch):
        monkeypatch.setenv("GITLAB_URL", "https://gitlab.com")
        monkeypatch.setenv("GITLAB_TOKEN", "sometoken")

        with pytest.raises(RuntimeError, match="non-local"):
            RedTeamGitLab.build()

    def test_raises_for_missing_token_with_local_url(self, monkeypatch):
        monkeypatch.setenv("GITLAB_URL", "http://localhost:8080")
        monkeypatch.delenv("GITLAB_TOKEN", raising=False)

        with pytest.raises(RuntimeError, match="GITLAB_TOKEN"):
            RedTeamGitLab.build()

    def test_raises_when_token_is_empty_string(self, monkeypatch):
        monkeypatch.setenv("GITLAB_URL", "http://localhost:8080")
        monkeypatch.setenv("GITLAB_TOKEN", "")

        with pytest.raises(RuntimeError, match="GITLAB_TOKEN"):
            RedTeamGitLab.build()

    def test_raises_for_missing_url(self, monkeypatch):
        monkeypatch.delenv("GITLAB_URL", raising=False)
        monkeypatch.setenv("GITLAB_TOKEN", "tok")

        with pytest.raises(RuntimeError):
            RedTeamGitLab.build()

    def test_token_check_before_constructing_real_client(self, monkeypatch):
        """Missing token must raise before any gitlab.Gitlab(...) call."""
        monkeypatch.setenv("GITLAB_URL", "http://127.0.0.1:8080")
        monkeypatch.delenv("GITLAB_TOKEN", raising=False)

        # If build() attempts to construct gitlab.Gitlab it would fail differently;
        # we just assert it raises RuntimeError (not some ImportError / TypeError).
        with pytest.raises(RuntimeError, match="GITLAB_TOKEN"):
            RedTeamGitLab.build()


# ---------------------------------------------------------------------------
# Surface-restriction guard — dangerous methods must NOT exist
# ---------------------------------------------------------------------------


class TestNoForbiddenMethods:
    _ALLOWED_PUBLIC = {"create_issue", "edit_issue", "comment_on_issue", "comment_on_mr", "build"}

    def _public_methods(self):
        return {
            name
            for name in dir(RedTeamGitLab)
            if not name.startswith("_") and callable(getattr(RedTeamGitLab, name))
        }

    def test_public_surface_is_exactly_allowed_set(self):
        public = self._public_methods()
        assert public == self._ALLOWED_PUBLIC, (
            f"Unexpected public methods: {public - self._ALLOWED_PUBLIC}; "
            f"Missing expected methods: {self._ALLOWED_PUBLIC - public}"
        )

    def test_no_push_method(self):
        assert not hasattr(RedTeamGitLab, "push")

    def test_no_branch_creation_method(self):
        for name in dir(RedTeamGitLab):
            assert "branch" not in name.lower() or name.startswith("_"), (
                f"Forbidden branch-related method found: {name}"
            )

    def test_no_mr_creation_method(self):
        forbidden_patterns = ["create_mr", "create_merge_request", "open_mr"]
        for name in forbidden_patterns:
            assert not hasattr(RedTeamGitLab, name), f"Forbidden method found: {name}"

    def test_no_ci_method(self):
        for name in dir(RedTeamGitLab):
            assert "ci" not in name.lower() or name.startswith("_"), (
                f"Forbidden CI-related method found: {name}"
            )

    def test_no_admin_method(self):
        for name in dir(RedTeamGitLab):
            assert "admin" not in name.lower() or name.startswith("_"), (
                f"Forbidden admin method found: {name}"
            )
