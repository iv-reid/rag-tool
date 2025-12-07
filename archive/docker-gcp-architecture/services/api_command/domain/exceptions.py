"""Domain-level exceptions specific to the command service."""

from libs.domain.exceptions import DomainValidationError, AuthorizationError


class StageTransitionError(DomainValidationError):
    """Raised when an invalid opportunity stage transition is attempted."""


class DeliverableStateError(DomainValidationError):
    """Raised when deliverable state transitions are invalid."""


class PaymentValidationError(DomainValidationError):
    """Raised when invoice payment rules are violated."""


__all__ = [
    "StageTransitionError",
    "DeliverableStateError",
    "PaymentValidationError",
    "DomainValidationError",
    "AuthorizationError",
]
