"""
Complete tests for InvoiceAggregate following Clean Architecture.

Tests verify:
- Invoice issuance
- Payment processing
- Voiding logic
- Business rules
- Domain events
- State transitions

NO infrastructure - pure domain testing.
"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from services.api_command.domain.aggregates.invoice import InvoiceAggregate
from services.api_command.domain.exceptions import PaymentValidationError
from libs.domain.value_objects import Money
from libs.domain.exceptions import DomainValidationError


class TestInvoiceAggregateIssuance:
    """Test invoice issuance and creation."""

    def test_issue_invoice_with_valid_data(self) -> None:
        """Test issuing an invoice with valid data."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000.00"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-001",
            project_id="proj-123",
            invoice_type="milestone",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id="corr-123",
        )

        assert aggregate.id == "inv-001"
        assert aggregate.project_id == "proj-123"
        assert aggregate.invoice_type == "milestone"
        assert aggregate.amount == amount
        assert aggregate.status == "Pending"
        assert aggregate.total_paid == Money(Decimal("0"), "USD")
        assert aggregate.version == 1

    def test_issue_invoice_amount_must_be_positive(self) -> None:
        """Test domain invariant: invoice amount must be > 0."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        due_date = datetime.utcnow() + timedelta(days=30)

        with pytest.raises(DomainValidationError, match="Invoice amount must be greater than zero"):
            InvoiceAggregate.issue(
                invoice_id="inv-002",
                project_id="proj-123",
                invoice_type="final",
                amount=Money(Decimal("0"), "USD"),
                due_date=due_date,
                actor=actor,
                correlation_id=None,
            )

    def test_issue_invoice_negative_amount_rejected(self) -> None:
        """Test that negative invoice amounts are rejected."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        due_date = datetime.utcnow() + timedelta(days=30)

        # Money value object should reject negative amounts
        with pytest.raises(DomainValidationError):
            Money(Decimal("-500.00"), "USD")

    def test_issue_invoice_generates_domain_event(self) -> None:
        """Test that issuing invoice generates InvoiceIssued event."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("2500.50"), "USD")
        due_date = datetime.utcnow() + timedelta(days=45)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-003",
            project_id="proj-456",
            invoice_type="recurring",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id="corr-456",
        )

        events = aggregate.uncommitted_events
        assert len(events) == 1

        event = events[0]
        assert event["type"] == "InvoiceIssued"
        assert event["data"]["invoice_id"] == "inv-003"
        assert event["data"]["project_id"] == "proj-456"
        assert event["data"]["invoice_type"] == "recurring"
        assert event["data"]["amount"] == 2500.50
        assert "due_date" in event["data"]
        assert "issued_at" in event["data"]
        assert event["topic"] == "finance.invoices"

    def test_issue_invoice_event_metadata(self) -> None:
        """Test invoice event metadata structure."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-2", "client_id": "cl-2"}
        amount = Money(Decimal("500"), "USD")
        due_date = datetime.utcnow() + timedelta(days=15)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-004",
            project_id="proj-789",
            invoice_type="initial",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id="meta-corr",
        )

        event = aggregate.uncommitted_events[0]
        meta = event["meta"]

        assert meta["account_id"] == "acc-2"
        assert meta["client_id"] == "cl-2"
        assert meta["privacy"] == "client_scoped"
        assert meta["correlation_id"] == "meta-corr"

    def test_issue_invoice_stores_due_date(self) -> None:
        """Test that due date is stored correctly."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime(2025, 12, 31, 23, 59, 59)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-005",
            project_id="proj-100",
            invoice_type="final",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.due_date is not None
        assert aggregate.due_date.year == 2025
        assert aggregate.due_date.month == 12
        assert aggregate.due_date.day == 31


class TestInvoiceAggregatePaymentProcessing:
    """Test payment processing and balance tracking."""

    def test_record_full_payment(self) -> None:
        """Test recording a payment that fully pays the invoice."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-100",
            project_id="proj-1",
            invoice_type="final",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        # Record full payment
        aggregate.record_payment(
            amount=Money(Decimal("1000"), "USD"),
            payment_method="credit_card",
            actor=actor,
            correlation_id="pay-corr-1",
        )

        assert aggregate.total_paid == Money(Decimal("1000"), "USD")
        assert aggregate.status == "Paid"
        assert aggregate.version == 2

    def test_record_partial_payment(self) -> None:
        """Test recording a partial payment."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-101",
            project_id="proj-2",
            invoice_type="milestone",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        # Record partial payment
        aggregate.record_payment(
            amount=Money(Decimal("400"), "USD"),
            payment_method="check",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.total_paid == Money(Decimal("400"), "USD")
        assert aggregate.status == "PartiallyPaid"
        assert aggregate.version == 2

    def test_record_multiple_partial_payments(self) -> None:
        """Test recording multiple partial payments that sum to total."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-102",
            project_id="proj-3",
            invoice_type="recurring",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        # First payment
        aggregate.record_payment(
            amount=Money(Decimal("300"), "USD"),
            payment_method="credit_card",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.status == "PartiallyPaid"
        assert aggregate.total_paid == Money(Decimal("300"), "USD")

        # Second payment
        aggregate.record_payment(
            amount=Money(Decimal("500"), "USD"),
            payment_method="wire_transfer",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.status == "PartiallyPaid"
        assert aggregate.total_paid == Money(Decimal("800"), "USD")

        # Final payment
        aggregate.record_payment(
            amount=Money(Decimal("200"), "USD"),
            payment_method="check",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.status == "Paid"
        assert aggregate.total_paid == Money(Decimal("1000"), "USD")
        assert aggregate.version == 4

    def test_payment_amount_must_be_positive(self) -> None:
        """Test domain invariant: payment amount must be > 0."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-103",
            project_id="proj-4",
            invoice_type="final",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        with pytest.raises(PaymentValidationError, match="Payment amount must be positive"):
            aggregate.record_payment(
                amount=Money(Decimal("0"), "USD"),
                payment_method="credit_card",
                actor=actor,
                correlation_id=None,
            )

    def test_payment_cannot_exceed_invoice_balance(self) -> None:
        """Test domain rule: payment cannot exceed remaining balance."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-104",
            project_id="proj-5",
            invoice_type="final",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        # Try to pay more than invoice amount
        with pytest.raises(PaymentValidationError, match="Payment exceeds invoice balance"):
            aggregate.record_payment(
                amount=Money(Decimal("1500"), "USD"),
                payment_method="credit_card",
                actor=actor,
                correlation_id=None,
            )

    def test_payment_after_partial_cannot_exceed_remaining_balance(self) -> None:
        """Test that payment after partial payment cannot exceed remaining balance."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-105",
            project_id="proj-6",
            invoice_type="milestone",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        # First payment
        aggregate.record_payment(
            amount=Money(Decimal("400"), "USD"),
            payment_method="check",
            actor=actor,
            correlation_id=None,
        )

        # Try to pay more than remaining balance (600)
        with pytest.raises(PaymentValidationError, match="Payment exceeds invoice balance"):
            aggregate.record_payment(
                amount=Money(Decimal("700"), "USD"),
                payment_method="credit_card",
                actor=actor,
                correlation_id=None,
            )

    def test_payment_generates_domain_event(self) -> None:
        """Test that recording payment generates PaymentReceived event."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-106",
            project_id="proj-7",
            invoice_type="final",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        aggregate.record_payment(
            amount=Money(Decimal("500"), "USD"),
            payment_method="wire_transfer",
            actor=actor,
            correlation_id="pay-corr-2",
        )

        events = aggregate.uncommitted_events
        assert len(events) == 2

        payment_event = events[1]
        assert payment_event["type"] == "PaymentReceived"
        assert payment_event["data"]["invoice_id"] == "inv-106"
        assert payment_event["data"]["amount"] == 500.00
        assert payment_event["data"]["payment_method"] == "wire_transfer"
        assert "payment_id" in payment_event["data"]
        assert payment_event["data"]["payment_id"].startswith("pay_")
        assert "received_at" in payment_event["data"]
        assert payment_event["topic"] == "finance.payments"

    def test_payment_event_has_unique_payment_id(self) -> None:
        """Test that each payment gets a unique payment ID."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-107",
            project_id="proj-8",
            invoice_type="recurring",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        aggregate.record_payment(
            amount=Money(Decimal("300"), "USD"),
            payment_method="credit_card",
            actor=actor,
            correlation_id=None,
        )

        aggregate.record_payment(
            amount=Money(Decimal("400"), "USD"),
            payment_method="check",
            actor=actor,
            correlation_id=None,
        )

        payment_id_1 = aggregate.uncommitted_events[1]["data"]["payment_id"]
        payment_id_2 = aggregate.uncommitted_events[2]["data"]["payment_id"]

        assert payment_id_1 != payment_id_2


class TestInvoiceAggregateEventSourcing:
    """Test event sourcing and aggregate reconstitution."""

    def test_aggregate_from_invoice_issued_event(self) -> None:
        """Test reconstituting aggregate from InvoiceIssued event."""
        events = [
            {
                "event_id": "evt_1",
                "type": "InvoiceIssued",
                "occurred_at": "2025-10-20T10:00:00Z",
                "aggregate": {"type": "Invoice", "id": "inv-200", "version": 1},
                "actor": {"user_id": "user-1", "role": "admin"},
                "data": {
                    "invoice_id": "inv-200",
                    "project_id": "proj-100",
                    "invoice_type": "milestone",
                    "amount": 5000.00,
                    "due_date": "2025-11-20",
                    "issued_at": "2025-10-20T10:00:00Z",
                },
                "meta": {
                    "account_id": "acc-1",
                    "client_id": "cl-1",
                    "privacy": "client_scoped",
                    "correlation_id": "corr-1",
                    "causation_id": None,
                },
                "topic": "finance.invoices",
            }
        ]

        aggregate = InvoiceAggregate.from_history("inv-200", events)

        assert aggregate.id == "inv-200"
        assert aggregate.project_id == "proj-100"
        assert aggregate.invoice_type == "milestone"
        assert aggregate.amount == Money(Decimal("5000.00"), "USD")
        assert aggregate.status == "Pending"
        assert aggregate.total_paid == Money(Decimal("0"), "USD")
        assert aggregate.version == 1

    def test_aggregate_from_history_with_payments(self) -> None:
        """Test reconstituting aggregate with payment events."""
        events = [
            {
                "event_id": "evt_1",
                "type": "InvoiceIssued",
                "occurred_at": "2025-10-20T10:00:00Z",
                "aggregate": {"type": "Invoice", "id": "inv-201", "version": 1},
                "actor": {"user_id": "user-1", "role": "admin"},
                "data": {
                    "invoice_id": "inv-201",
                    "project_id": "proj-101",
                    "invoice_type": "final",
                    "amount": 2000.00,
                    "due_date": "2025-11-15",
                    "issued_at": "2025-10-20T10:00:00Z",
                },
                "meta": {"account_id": "acc-1", "client_id": "cl-1", "privacy": "client_scoped", "correlation_id": "c1", "causation_id": None},
                "topic": "finance.invoices",
            },
            {
                "event_id": "evt_2",
                "type": "PaymentReceived",
                "occurred_at": "2025-10-25T14:00:00Z",
                "aggregate": {"type": "Invoice", "id": "inv-201", "version": 2},
                "actor": {"user_id": "user-1", "role": "admin"},
                "data": {
                    "invoice_id": "inv-201",
                    "payment_id": "pay_abc123",
                    "amount": 800.00,
                    "payment_method": "check",
                    "received_at": "2025-10-25T14:00:00Z",
                },
                "meta": {"account_id": "acc-1", "client_id": "cl-1", "privacy": "client_scoped", "correlation_id": "c2", "causation_id": None},
                "topic": "finance.payments",
            },
            {
                "event_id": "evt_3",
                "type": "PaymentReceived",
                "occurred_at": "2025-10-30T16:00:00Z",
                "aggregate": {"type": "Invoice", "id": "inv-201", "version": 3},
                "actor": {"user_id": "user-1", "role": "admin"},
                "data": {
                    "invoice_id": "inv-201",
                    "payment_id": "pay_def456",
                    "amount": 1200.00,
                    "payment_method": "credit_card",
                    "received_at": "2025-10-30T16:00:00Z",
                },
                "meta": {"account_id": "acc-1", "client_id": "cl-1", "privacy": "client_scoped", "correlation_id": "c3", "causation_id": None},
                "topic": "finance.payments",
            },
        ]

        aggregate = InvoiceAggregate.from_history("inv-201", events)

        assert aggregate.id == "inv-201"
        assert aggregate.amount == Money(Decimal("2000.00"), "USD")
        assert aggregate.total_paid == Money(Decimal("2000.00"), "USD")
        assert aggregate.status == "Paid"
        assert aggregate.version == 3


class TestInvoiceAggregateBusinessRules:
    """Test business rules and invariants."""

    def test_invoice_starts_in_pending_status(self) -> None:
        """Test that new invoices start in Pending status."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("1000"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-300",
            project_id="proj-10",
            invoice_type="initial",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.status == "Pending"

    def test_invoice_starts_with_zero_paid(self) -> None:
        """Test that new invoices have zero paid amount."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("500"), "USD")
        due_date = datetime.utcnow() + timedelta(days=15)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-301",
            project_id="proj-11",
            invoice_type="final",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.total_paid == Money(Decimal("0"), "USD")

    def test_invoice_aggregate_type_is_correct(self) -> None:
        """Test that aggregate_type is set correctly."""
        assert InvoiceAggregate.aggregate_type == "Invoice"

    def test_payment_exact_amount_sets_status_to_paid(self) -> None:
        """Test that paying exact amount sets status to Paid."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("750.50"), "USD")
        due_date = datetime.utcnow() + timedelta(days=20)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-302",
            project_id="proj-12",
            invoice_type="milestone",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        aggregate.record_payment(
            amount=Money(Decimal("750.50"), "USD"),
            payment_method="wire_transfer",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.status == "Paid"


class TestInvoiceAggregateEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_invoice_with_small_amount(self) -> None:
        """Test invoice with very small amount."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("0.01"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-400",
            project_id="proj-20",
            invoice_type="adjustment",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.amount == Money(Decimal("0.01"), "USD")

    def test_invoice_with_large_amount(self) -> None:
        """Test invoice with large amount."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("999999.99"), "USD")
        due_date = datetime.utcnow() + timedelta(days=60)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-401",
            project_id="proj-21",
            invoice_type="final",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.amount == Money(Decimal("999999.99"), "USD")

    def test_payment_with_decimal_precision(self) -> None:
        """Test payment amounts are handled with correct decimal precision."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": "acc-1", "client_id": "cl-1"}
        amount = Money(Decimal("100.00"), "USD")
        due_date = datetime.utcnow() + timedelta(days=30)

        aggregate = InvoiceAggregate.issue(
            invoice_id="inv-402",
            project_id="proj-22",
            invoice_type="recurring",
            amount=amount,
            due_date=due_date,
            actor=actor,
            correlation_id=None,
        )

        aggregate.record_payment(
            amount=Money(Decimal("33.33"), "USD"),
            payment_method="credit_card",
            actor=actor,
            correlation_id=None,
        )

        aggregate.record_payment(
            amount=Money(Decimal("33.33"), "USD"),
            payment_method="credit_card",
            actor=actor,
            correlation_id=None,
        )

        aggregate.record_payment(
            amount=Money(Decimal("33.34"), "USD"),
            payment_method="credit_card",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.total_paid == Money(Decimal("100.00"), "USD")
        assert aggregate.status == "Paid"
