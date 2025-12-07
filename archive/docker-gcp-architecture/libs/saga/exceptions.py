"""Saga-specific exceptions."""


class SagaError(Exception):
    """Base exception for saga-related errors."""


class SagaCompensationError(SagaError):
    """Raised when saga compensation fails."""


class SagaTimeoutError(SagaError):
    """Raised when saga execution exceeds timeout."""


class SagaStateError(SagaError):
    """Raised when saga is in invalid state for operation."""


__all__ = [
    "SagaError",
    "SagaCompensationError",
    "SagaTimeoutError",
    "SagaStateError",
]
