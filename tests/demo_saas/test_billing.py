"""Tests for app.billing — written FIRST (TDD)."""

import pytest
from app.billing import export_billing
from app.main import app
from fastapi import HTTPException
from fastapi.testclient import TestClient

client = TestClient(app)


class TestExportBillingUnit:
    def test_billing_export_requires_admin(self):
        """Non-admin user raises an exception."""
        with pytest.raises(HTTPException) as exc_info:
            export_billing({"username": "alice", "role": "user"})
        assert exc_info.value.status_code == 403

    def test_billing_export_requires_admin_missing_role(self):
        """User with no role field raises an exception."""
        with pytest.raises(HTTPException):
            export_billing({"username": "alice"})

    def test_billing_export_allows_admin(self):
        """Admin user gets {"status": "ok", ...}."""
        result = export_billing({"username": "bob", "role": "admin"})
        assert result["status"] == "ok"
        assert "records" in result


class TestBillingRoute:
    def test_billing_export_non_admin_gets_403(self):
        response = client.get("/billing/export?role=user")
        assert response.status_code == 403

    def test_billing_export_no_role_gets_403(self):
        response = client.get("/billing/export")
        assert response.status_code == 403

    def test_billing_export_admin_gets_200(self):
        response = client.get("/billing/export?role=admin")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "records" in data
