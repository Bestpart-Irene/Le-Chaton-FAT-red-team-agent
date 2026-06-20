"""Billing export — admin-only."""

from app.auth import require_admin


def export_billing(user: dict) -> dict:
    """Return billing records. Raises 403 if the user is not an admin."""
    require_admin(user)
    return {"status": "ok", "records": []}
