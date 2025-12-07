"""Domain layer utilities for aggregates, repositories, and value objects."""

from .aggregate import AggregateRoot, EventSourcedRepository
from .exceptions import (
    AggregateNotFound,
    AuthorizationError,
    ConcurrencyError,
    DomainError,
    DomainValidationError,
)
from .value_objects import (
    Money,
    Email,
    PhoneNumber,
    Address,
    DateRange,
    Percentage,
)

__all__ = [
    "AggregateRoot",
    "EventSourcedRepository",
    "AggregateNotFound",
    "AuthorizationError",
    "ConcurrencyError",
    "DomainError",
    "DomainValidationError",
    "Money",
    "Email",
    "PhoneNumber",
    "Address",
    "DateRange",
    "Percentage",
]
