"""Invoice aggregate persistence and payment validation tests."""

from datetime import datetime

import pytest

from libs.domain.value_objects import Money
from services.api_command.domain.aggregates.invoice import InvoiceAggregate
from services.api_command.domain.exceptions import PaymentValidationError
from services.api_command.domain.repositories import InvoiceRepository


@pytest.mark.asyncio
async def test_issue_and_pay_invoice(event_store, actor_factory):
    repo = InvoiceRepository(event_store)
    actor = actor_factory("finance")

    invoice = InvoiceAggregate.issue(
        "inv-1",
        project_id="proj-1",
        invoice_type="milestone",
        amount=Money(1000, "USD"),
        due_date=datetime(2025, 1, 31),
        actor=actor,
        correlation_id=None,
    )
    await repo.save(invoice)

    reloaded = await repo.get("inv-1")
    reloaded.record_payment(
        amount=Money(500, "USD"),
        payment_method="wire",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(reloaded)

    assert reloaded.status == "PartiallyPaid"


@pytest.mark.asyncio
async def test_overpayment_raises(event_store, actor_factory):
    repo = InvoiceRepository(event_store)
    actor = actor_factory("finance")

    invoice = InvoiceAggregate.issue(
        "inv-2",
        project_id="proj-1",
        invoice_type="milestone",
        amount=Money(100, "USD"),
        due_date=datetime(2025, 1, 31),
        actor=actor,
        correlation_id=None,
    )

    with pytest.raises(PaymentValidationError):
        invoice.record_payment(
            amount=Money(200, "USD"),
            payment_method="wire",
            actor=actor,
            correlation_id=None,
        )
