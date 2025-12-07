#!/usr/bin/env python3
"""
Quick verification script for Agency OS schemas.

Run this to ensure all schemas are properly structured and importable.
"""

from datetime import datetime, timedelta
from uuid import uuid4


def test_events():
    """Test event models."""
    from events import (
        EventEnvelope,
        AggregateInfo,
        ActorInfo,
        EventMeta,
        PrivacyLevel,
        AccountCreated,
        ProposalDrafted,
    )

    print("Testing Events...")

    # Test EventEnvelope
    event = EventEnvelope(
        type="account.created",
        aggregate=AggregateInfo(type="account", id=uuid4(), version=1),
        actor=ActorInfo(user_id=uuid4(), role="admin"),
        data={"account_name": "Test Corp"},
        meta=EventMeta(account_id=uuid4(), privacy=PrivacyLevel.INTERNAL),
    )
    assert event.type == "account.created"
    print("  ✓ EventEnvelope")

    # Test AccountCreated
    account_created = AccountCreated(
        account_id=uuid4(),
        account_name="Acme Corp",
        account_type="enterprise",
        owner_id=uuid4(),
    )
    assert account_created.account_name == "Acme Corp"
    print("  ✓ AccountCreated")

    # Test ProposalDrafted
    proposal = ProposalDrafted(
        proposal_id=uuid4(),
        opportunity_id=uuid4(),
        account_id=uuid4(),
        title="Test Proposal",
        content="Proposal content",
        pricing={"total": 50000.00},
        valid_until=datetime.utcnow() + timedelta(days=30),
        drafted_by=uuid4(),
    )
    assert proposal.pricing["total"] == 50000.00
    print("  ✓ ProposalDrafted")

    print("Events: All tests passed! ✓\n")


def test_commands():
    """Test command models."""
    from commands import Command, CreateAccount, DraftProposal

    print("Testing Commands...")

    # Test CreateAccount
    cmd = CreateAccount(
        actor={"user_id": str(uuid4()), "role": "admin"},
        account_id=uuid4(),
        account_name="Test Account",
        account_type="agency",
        owner_id=uuid4(),
    )
    assert cmd.account_name == "Test Account"
    print("  ✓ CreateAccount")

    # Test DraftProposal
    proposal_cmd = DraftProposal(
        actor={"user_id": str(uuid4()), "role": "sales"},
        account_id=uuid4(),
        opportunity_id=uuid4(),
        title="Test Proposal",
        content="Content here",
        pricing={"total": 25000.00},
    )
    assert proposal_cmd.pricing["total"] == 25000.00
    print("  ✓ DraftProposal")

    print("Commands: All tests passed! ✓\n")


def test_aggregates():
    """Test aggregate models."""
    from aggregates import (
        Account,
        AccountStatus,
        Proposal,
        ProposalStatus,
        Invoice,
        InvoiceStatus,
    )

    print("Testing Aggregates...")

    # Test Account
    account = Account(
        account_name="Test Corp",
        account_type="enterprise",
        owner_id=uuid4(),
    )
    assert account.status == AccountStatus.PENDING
    assert account.version == 0

    # Apply event
    account.apply({"type": "account.created"})
    assert account.status == AccountStatus.ACTIVE
    assert account.version == 1
    print("  ✓ Account with event sourcing")

    # Test Proposal
    proposal = Proposal(
        account_id=uuid4(),
        opportunity_id=uuid4(),
        title="Test Proposal",
        content="Content",
        pricing={"total": 10000},
        drafted_by=uuid4(),
    )
    assert proposal.status == ProposalStatus.DRAFT

    proposal.apply({"type": "proposal.shared", "data": {}})
    assert proposal.status == ProposalStatus.SHARED
    assert proposal.version == 1
    print("  ✓ Proposal with state transitions")

    # Test Invoice
    invoice = Invoice(
        account_id=uuid4(),
        contract_id=uuid4(),
        invoice_number="INV-001",
        line_items=[{"description": "Service", "amount": 1000}],
        subtotal=1000.00,
        tax=100.00,
        total=1100.00,
        issued_by=uuid4(),
    )
    assert invoice.status == InvoiceStatus.DRAFT
    assert invoice.amount_due == 1100.00

    invoice.apply({
        "type": "payment.received",
        "data": {"amount": 500.00, "payment_method": "card"}
    })
    assert invoice.amount_paid == 500.00
    assert invoice.amount_due == 600.00
    assert invoice.status == InvoiceStatus.PARTIALLY_PAID
    print("  ✓ Invoice with payment tracking")

    print("Aggregates: All tests passed! ✓\n")


def test_validation():
    """Test validation rules."""
    from events import ProposalDrafted, InvoiceIssued
    from commands import CreateAccount
    from pydantic import ValidationError

    print("Testing Validation Rules...")

    # Test negative value validation
    try:
        InvoiceIssued(
            invoice_id=uuid4(),
            contract_id=uuid4(),
            account_id=uuid4(),
            invoice_number="INV-001",
            line_items=[{"description": "Test", "amount": 100}],
            subtotal=100.00,
            tax=10.00,
            total=-1.00,  # Invalid negative
            due_date=datetime.utcnow(),
            issued_by=uuid4(),
        )
        assert False, "Should have raised validation error"
    except ValidationError:
        print("  ✓ Negative value validation")

    # Test empty string validation
    try:
        CreateAccount(
            actor={"role": "admin"},
            account_id=uuid4(),
            account_name="  ",  # Empty after strip
            account_type="agency",
            owner_id=uuid4(),
        )
        assert False, "Should have raised validation error"
    except ValidationError:
        print("  ✓ Empty string validation")

    # Test pricing validation
    try:
        ProposalDrafted(
            proposal_id=uuid4(),
            opportunity_id=uuid4(),
            account_id=uuid4(),
            title="Test",
            content="Content",
            pricing={},  # Missing 'total'
            valid_until=datetime.utcnow(),
            drafted_by=uuid4(),
        )
        assert False, "Should have raised validation error"
    except ValidationError:
        print("  ✓ Pricing structure validation")

    print("Validation: All tests passed! ✓\n")


def main():
    """Run all verification tests."""
    print("=" * 60)
    print("Agency OS Schemas Verification")
    print("=" * 60 + "\n")

    try:
        test_events()
        test_commands()
        test_aggregates()
        test_validation()

        print("=" * 60)
        print("ALL TESTS PASSED! ✓")
        print("=" * 60)
        print("\nThe schemas library is properly configured and ready to use.")

    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
