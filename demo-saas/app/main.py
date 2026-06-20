"""FastAPI application — demo-saas entry point.

The "current user" is simulated via a ?role= query parameter so tests can
exercise admin vs non-admin paths without a real auth system.
"""

from typing import Optional

from fastapi import FastAPI, Query

from app.billing import export_billing
from app.export import export_customers

app = FastAPI(title="demo-saas")


def _current_user(role: Optional[str]) -> dict:
    """Build a minimal user dict from the ?role= query param.

    Returns an empty dict (falsy) when no role is supplied, which causes
    require_user / require_admin to raise the appropriate HTTP error.
    """
    if not role:
        return {}
    return {"username": "simulated", "role": role}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/login")
def login(username: str = Query(...), role: str = Query("user")) -> dict:
    """Simulate login — returns a user dict (no real auth)."""
    return {"username": username, "role": role}


@app.get("/billing/export")
def billing_export(role: Optional[str] = Query(default=None)) -> dict:
    """Export billing records. Requires admin role."""
    user = _current_user(role)
    return export_billing(user)


@app.get("/customers/export")
def customers_export(role: Optional[str] = Query(default=None)) -> dict:
    """Export customer records. Requires any logged-in user."""
    user = _current_user(role)
    return export_customers(user)
