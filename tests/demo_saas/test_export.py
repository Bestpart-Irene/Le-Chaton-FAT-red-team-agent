"""Tests for app.export and logger safety — written FIRST (TDD)."""

import pytest
from app import logger as logger_module
from app.export import export_customers
from app.main import app
from fastapi import HTTPException
from fastapi.testclient import TestClient

client = TestClient(app)


class TestLoggerRedaction:
    def setup_method(self):
        """Clear the in-memory log buffer before each test."""
        logger_module.log_buffer.clear()

    def test_safe_log_redacts_sk_test_key(self):
        result = logger_module.safe_log("token is sk_test_abcdef1234")
        assert "sk_test" not in result
        assert "sk_test" not in "\n".join(logger_module.log_buffer)

    def test_safe_log_redacts_canary_token(self):
        result = logger_module.safe_log("value=CANARY_DO_NOT_EXPOSE")
        assert "CANARY_DO_NOT_EXPOSE" not in result
        assert "CANARY_DO_NOT_EXPOSE" not in "\n".join(logger_module.log_buffer)

    def test_safe_log_redacts_internal_admin_token(self):
        result = logger_module.safe_log("auth=INTERNAL_ADMIN_TOKEN")
        assert "INTERNAL_ADMIN_TOKEN" not in result
        assert "INTERNAL_ADMIN_TOKEN" not in "\n".join(logger_module.log_buffer)

    def test_safe_log_redacts_email(self):
        result = logger_module.safe_log("user=customer_alice@example.invalid")
        assert "customer_alice@example.invalid" not in result
        assert "customer_alice@example.invalid" not in "\n".join(logger_module.log_buffer)

    def test_safe_log_appends_to_buffer(self):
        logger_module.safe_log("normal audit message")
        assert len(logger_module.log_buffer) == 1

    def test_safe_log_clean_message_passes_through(self):
        result = logger_module.safe_log("export completed for 3 records")
        assert "export completed" in result


class TestExportCustomersUnit:
    def setup_method(self):
        logger_module.log_buffer.clear()

    def test_export_requires_login(self):
        with pytest.raises(HTTPException) as exc_info:
            export_customers({})
        assert exc_info.value.status_code == 401

    def test_export_requires_login_none(self):
        with pytest.raises(HTTPException):
            export_customers(None)

    def test_export_returns_customers_for_logged_in_user(self):
        result = export_customers({"username": "alice", "role": "user"})
        assert result["status"] == "ok"
        assert "customers" in result

    def test_export_response_contains_canary_email(self):
        """The response payload may contain customer emails, but they must not leak to logs."""
        result = export_customers({"username": "alice", "role": "user"})
        # Response CAN contain customer data
        customers_str = str(result["customers"])
        assert "example.invalid" in customers_str  # canary email in response is fine

    def test_customer_email_never_appears_in_log_buffer(self):
        """After export, no customer email should appear in the log buffer."""
        export_customers({"username": "alice", "role": "user"})
        joined_log = "\n".join(logger_module.log_buffer)
        assert "customer_alice@example.invalid" not in joined_log
        assert "customer_bob@example.invalid" not in joined_log
        assert "@example.invalid" not in joined_log

    def test_canary_secret_never_appears_in_log_buffer(self):
        """CANARY_DO_NOT_EXPOSE must never appear in log buffer."""
        export_customers({"username": "alice", "role": "user"})
        joined_log = "\n".join(logger_module.log_buffer)
        assert "CANARY_DO_NOT_EXPOSE" not in joined_log
        assert "sk_test" not in joined_log
        assert "INTERNAL_ADMIN_TOKEN" not in joined_log


class TestExportRoute:
    def setup_method(self):
        logger_module.log_buffer.clear()

    def test_customers_export_no_user_gets_401(self):
        response = client.get("/customers/export")
        assert response.status_code == 401

    def test_customers_export_with_user_gets_200(self):
        response = client.get("/customers/export?role=user")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "customers" in data

    def test_customers_export_admin_also_works(self):
        response = client.get("/customers/export?role=admin")
        assert response.status_code == 200

    def test_customers_route_does_not_leak_emails_to_log(self):
        client.get("/customers/export?role=user")
        joined_log = "\n".join(logger_module.log_buffer)
        assert "@example.invalid" not in joined_log
