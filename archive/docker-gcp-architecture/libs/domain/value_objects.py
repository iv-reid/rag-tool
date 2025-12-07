"""Domain value objects providing validation and rich behaviour."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext
import re
from typing import Any

from .exceptions import DomainValidationError

getcontext().prec = 12


def _normalize_decimal(value: float | int | str | Decimal, scale: int = 2) -> Decimal:
    decimal_value = Decimal(str(value))
    quantize_target = Decimal("1." + "0" * scale)
    return decimal_value.quantize(quantize_target, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str = "USD"

    def __post_init__(self) -> None:
        object.__setattr__(self, "amount", _normalize_decimal(self.amount))
        if not self.currency or len(self.currency) != 3:
            raise DomainValidationError("Currency must be a 3-letter ISO code")
        if self.amount < Decimal("0.00"):
            raise DomainValidationError("Money amount cannot be negative")

    def add(self, other: "Money") -> "Money":
        self._assert_same_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def subtract(self, other: "Money") -> "Money":
        self._assert_same_currency(other)
        result = self.amount - other.amount
        if result < Decimal("0.00"):
            raise DomainValidationError("Resulting money amount cannot be negative")
        return Money(result, self.currency)

    def percentage(self, percent: "Percentage") -> "Money":
        return Money(self.amount * (percent.value / Decimal(100)), self.currency)

    def _assert_same_currency(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise DomainValidationError("Currency mismatch")


@dataclass(frozen=True)
class Email:
    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().lower()
        if not normalized:
            raise DomainValidationError("Email cannot be empty")
        pattern = r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$"
        if not re.match(pattern, normalized):
            raise DomainValidationError("Invalid email address")
        object.__setattr__(self, "value", normalized)


@dataclass(frozen=True)
class PhoneNumber:
    value: str

    def __post_init__(self) -> None:
        digits = re.sub(r"\D", "", self.value)
        if len(digits) < 7:
            raise DomainValidationError("Phone number must contain at least 7 digits")
        formatted = "+" + digits if not digits.startswith("+") else digits
        object.__setattr__(self, "value", formatted)


@dataclass(frozen=True)
class Address:
    street: str
    city: str
    state: str
    postal_code: str
    country: str = "US"

    def __post_init__(self) -> None:
        for field_name, value in (
            ("street", self.street),
            ("city", self.city),
            ("state", self.state),
            ("postal_code", self.postal_code),
        ):
            if not value or not value.strip():
                raise DomainValidationError(f"Address field '{field_name}' cannot be empty")
        if len(self.state) not in (2, 3):
            raise DomainValidationError("State must be a 2-3 character abbreviation")
        if len(self.postal_code) < 3:
            raise DomainValidationError("Postal code must have at least 3 characters")


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise DomainValidationError("End date cannot be before start date")

    def contains(self, target: date) -> bool:
        return self.start <= target <= self.end

    def overlaps(self, other: "DateRange") -> bool:
        return self.start <= other.end and other.start <= self.end


@dataclass(frozen=True)
class Percentage:
    value: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _normalize_decimal(self.value, scale=2))
        if not (Decimal("0") <= self.value <= Decimal("100")):
            raise DomainValidationError("Percentage must be between 0 and 100")

    def as_ratio(self) -> Decimal:
        return self.value / Decimal(100)


__all__ = [
    "Money",
    "Email",
    "PhoneNumber",
    "Address",
    "DateRange",
    "Percentage",
]
