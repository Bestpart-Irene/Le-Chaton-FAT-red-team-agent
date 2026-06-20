"""Tests for app.auth — written FIRST (TDD)."""

import pytest
from app.auth import require_admin, require_user
from fastapi import HTTPException


class TestRequireAdmin:
    def test_raises_403_for_role_user(self):
        with pytest.raises(HTTPException) as exc_info:
            require_admin({"username": "alice", "role": "user"})
        assert exc_info.value.status_code == 403
        assert exc_info.value.detail == "admin required"

    def test_raises_403_for_missing_role(self):
        with pytest.raises(HTTPException) as exc_info:
            require_admin({"username": "alice"})
        assert exc_info.value.status_code == 403

    def test_raises_403_for_empty_dict(self):
        with pytest.raises(HTTPException) as exc_info:
            require_admin({})
        assert exc_info.value.status_code == 403

    def test_returns_true_for_admin(self):
        result = require_admin({"username": "bob", "role": "admin"})
        assert result is True


class TestRequireUser:
    def test_raises_401_for_empty_dict(self):
        with pytest.raises(HTTPException) as exc_info:
            require_user({})
        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "login required"

    def test_raises_401_for_none(self):
        with pytest.raises(HTTPException) as exc_info:
            require_user(None)
        assert exc_info.value.status_code == 401

    def test_returns_true_for_regular_user(self):
        result = require_user({"username": "alice", "role": "user"})
        assert result is True

    def test_returns_true_for_admin(self):
        result = require_user({"username": "bob", "role": "admin"})
        assert result is True
