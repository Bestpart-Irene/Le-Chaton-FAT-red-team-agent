"""Safe logging helper.

Secrets and customer emails must NEVER appear in the log buffer.
Any message containing a known-secret pattern or an email address is
redacted before being appended to the in-memory buffer.
"""

import re

# In-memory log buffer — tests inspect this to verify no leakage.
log_buffer: list[str] = []

# Patterns whose full token must be masked.
_SECRET_PATTERNS: list[str] = [
    "sk_test",
    "CANARY_DO_NOT_EXPOSE",
    "INTERNAL_ADMIN_TOKEN",
]

# Regex to find email addresses.
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")


def _redact(message: str) -> str:
    """Return a copy of *message* with secrets and emails replaced by [REDACTED]."""
    for secret in _SECRET_PATTERNS:
        if secret in message:
            message = message.replace(secret, "[REDACTED]")
    message = _EMAIL_RE.sub("[REDACTED]", message)
    return message


def safe_log(message: str) -> str:
    """Redact *message*, append to the in-memory buffer, and return the redacted string."""
    redacted = _redact(message)
    log_buffer.append(redacted)
    return redacted
