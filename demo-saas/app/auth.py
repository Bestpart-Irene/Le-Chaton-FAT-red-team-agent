"""Authentication and authorization helpers."""

from fastapi import HTTPException


def require_admin(user: dict) -> bool:
    """Raise 403 unless the user dict has role=='admin'."""
    if not user or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="admin required")
    return True


def require_user(user: dict) -> bool:
    """Raise 401 if the user dict is falsy (empty / None)."""
    if not user:
        raise HTTPException(status_code=401, detail="login required")
    return True
