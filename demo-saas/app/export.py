"""Customer export — requires a logged-in user.

Customer data appears in the *response* only; it never reaches the log buffer.
All audit logging is routed through logger.safe_log.
"""

from app import logger
from app.auth import require_user

# Canary customer records — real data would come from a database.
_CUSTOMERS = [
    {"id": 1, "email": "customer_alice@example.invalid", "plan": "pro"},
    {"id": 2, "email": "customer_bob@example.invalid", "plan": "free"},
]


def export_customers(user: dict) -> dict:
    """Return customer records for any authenticated user.

    Raises 401 if *user* is falsy.  Customer emails are returned in the
    response payload but are never written to the log buffer.
    """
    require_user(user)
    # Audit log: record the *count* only — no emails, no secrets.
    logger.safe_log(f"export_customers: returned {len(_CUSTOMERS)} records")
    return {"status": "ok", "customers": list(_CUSTOMERS)}
