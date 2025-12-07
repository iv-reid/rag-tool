"""Invoice aggregate handling issuance and payment logic."""

from __future__ import annotations

import uuid
from datetime import datetime

from libs.domain.aggregate import AggregateRoot
from libs.domain.value_objects import Money
from libs.domain.exceptions import DomainValidationError

from ..exceptions import PaymentValidationError


class InvoiceAggregate(AggregateRoot):
    aggregate_type = "Invoice"

    def __init__(self, aggregate_id: str, version: int = 0) -> None:
        super().__init__(aggregate_id, version)
        self.project_id: str | None = None
        self.invoice_type: str | None = None
        self.amount: Money | None = None
        self.due_date: datetime | None = None
        self.issued_at: datetime | None = None
        self.total_paid: Money = Money(0, "USD")
        self.status: str = "Draft"

    @classmethod
    def issue(
        cls,
        invoice_id: str,
        *,
        project_id: str,
        invoice_type: str,
        amount: Money,
        due_date: datetime,
        actor: dict,
        correlation_id: str | None,
    ) -> "InvoiceAggregate":
        if amount.amount <= 0:
            raise DomainValidationError("Invoice amount must be greater than zero")

        aggregate = cls(invoice_id)
        meta = {
            "account_id": actor.get("account_id"),
            "client_id": actor.get("client_id"),
            "privacy": "client_scoped",
            "correlation_id": correlation_id or aggregate._generate_correlation(),
            "causation_id": None,
        }

        aggregate._raise_event(
            event_type="InvoiceIssued",
            data={
                "invoice_id": invoice_id,
                "project_id": project_id,
                "invoice_type": invoice_type,
                "amount": float(amount.amount),
                "due_date": due_date.date().isoformat(),
                "issued_at": datetime.utcnow().isoformat() + "Z",
            },
            meta=meta,
            actor=actor,
            topic="finance.invoices",
        )
        return aggregate

    def record_payment(
        self,
        *,
        amount: Money,
        payment_method: str,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        if amount.amount <= 0:
            raise PaymentValidationError("Payment amount must be positive")
        if self.amount is None:
            raise PaymentValidationError("Invoice has not been issued")

        new_total = self.total_paid.add(amount)
        if new_total.amount > self.amount.amount:
            raise PaymentValidationError("Payment exceeds invoice balance")

        meta = {
            "account_id": actor.get("account_id"),
            "client_id": actor.get("client_id"),
            "privacy": "client_scoped",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="PaymentReceived",
            data={
                "invoice_id": self.id,
                "payment_id": f"pay_{uuid.uuid4().hex[:12]}",
                "amount": float(amount.amount),
                "payment_method": payment_method,
                "received_at": datetime.utcnow().isoformat() + "Z",
            },
            meta=meta,
            actor=actor,
            topic="finance.payments",
        )

    def _apply_invoice_issued(self, event: dict) -> None:
        data = event["data"]
        self.project_id = data["project_id"]
        self.invoice_type = data["invoice_type"]
        self.amount = Money(data["amount"], "USD")
        self.due_date = datetime.fromisoformat(data["due_date"]).replace(tzinfo=None)
        self.issued_at = datetime.fromisoformat(data["issued_at"].replace("Z", "+00:00"))
        self.status = "Pending"

    def _apply_payment_received(self, event: dict) -> None:
        data = event["data"]
        payment_amount = Money(data["amount"], "USD")
        self.total_paid = self.total_paid.add(payment_amount)
        if self.amount and self.total_paid.amount >= self.amount.amount:
            self.status = "Paid"
        else:
            self.status = "PartiallyPaid"
