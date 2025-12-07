"""Domain-layer specific exceptions."""

class DomainError(Exception):
    """Base exception for domain layer."""


class DomainValidationError(DomainError):
    """Raised when domain invariants are violated."""


class AggregateNotFound(DomainError):
    """Raised when an aggregate cannot be reconstructed from history."""


class ConcurrencyError(DomainError):
    """Raised when optimistic concurrency control detects a conflict."""


class AuthorizationError(DomainError):
    """Raised when an actor is not authorized to perform an action."""


__all__ = [
    "DomainError",
    "DomainValidationError",
    "AggregateNotFound",
    "ConcurrencyError",
    "AuthorizationError",
]
