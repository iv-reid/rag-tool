import datetime
import pytest
from decimal import Decimal

from libs.domain.value_objects import (
    Money,
    Email,
    PhoneNumber,
    Address,
    DateRange,
    Percentage,
)
from libs.domain.exceptions import DomainValidationError


def test_money_addition_and_validation():
    amount = Money(10.50, "USD")
    other = Money("5.25", "USD")
    result = amount.add(other)
    assert result.amount == Decimal("15.75")

    with pytest.raises(DomainValidationError):
        Money(-1, "USD")

    with pytest.raises(DomainValidationError):
        amount.add(Money(1, "EUR"))


def test_email_normalization_and_validation():
    email = Email("Test@Example.COM ")
    assert email.value == "test@example.com"

    with pytest.raises(DomainValidationError):
        Email("invalid-email")


def test_phone_number_formatting():
    phone = PhoneNumber("(555) 123-4567")
    assert phone.value == "+5551234567"

    with pytest.raises(DomainValidationError):
        PhoneNumber("123")


def test_address_validation():
    address = Address(
        street="1 Main St",
        city="Metropolis",
        state="CA",
        postal_code="90210",
    )
    assert address.city == "Metropolis"

    with pytest.raises(DomainValidationError):
        Address(street="", city="", state="CA", postal_code="12345")


def test_date_range_validation_and_overlap():
    start = datetime.date(2024, 1, 1)
    end = datetime.date(2024, 1, 31)
    range1 = DateRange(start, end)
    range2 = DateRange(datetime.date(2024, 1, 15), datetime.date(2024, 2, 1))
    assert range1.contains(datetime.date(2024, 1, 10))
    assert range1.overlaps(range2)

    with pytest.raises(DomainValidationError):
        DateRange(datetime.date(2024, 2, 1), datetime.date(2024, 1, 1))


def test_percentage_bounds():
    pct = Percentage(Decimal("12.5"))
    assert pct.value == Decimal("12.50")
    assert pct.as_ratio() == Decimal("0.1250")

    with pytest.raises(DomainValidationError):
        Percentage(200)
