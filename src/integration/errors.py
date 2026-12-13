class TransientError(Exception):
    """Retry later (dependency down, timeout)."""

class PermanentError(Exception):
    """Never retry (invalid message): goes straight to the dead-letter queue."""
