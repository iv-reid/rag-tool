"""
Complete tests for AccountAggregate following Clean Architecture.

Tests verify:
- Account creation
- Account updates
- State transitions
- Business rules
- Domain events
- Event sourcing
- Aggregate reconstitution

NO infrastructure - pure domain testing.
"""

import pytest
from services.api_command.domain.aggregates.account import AccountAggregate
from libs.domain.value_objects import Email
from libs.domain.exceptions import DomainValidationError


class TestAccountAggregateCreation:
    """Test account creation and business rules."""

    def test_create_account_with_required_fields(self) -> None:
        """Test creating account with all required fields."""
        actor = {
            "user_id": "user-123",
            "role": "admin",
            "account_id": None,
            "client_id": None,
        }

        aggregate = AccountAggregate.create(
            account_id="acc-001",
            name="Acme Corporation",
            industry="Technology",
            website="https://acme.com",
            actor=actor,
            correlation_id="corr-123",
        )

        assert aggregate.id == "acc-001"
        assert aggregate.name == "Acme Corporation"
        assert aggregate.industry == "Technology"
        assert aggregate.website == "https://acme.com"
        assert aggregate.owner_id == "user-123"
        assert aggregate.status == "active"
        assert aggregate.version == 1

    def test_create_account_without_website(self) -> None:
        """Test creating account without optional website."""
        actor = {
            "user_id": "user-123",
            "role": "admin",
            "account_id": None,
            "client_id": None,
        }

        aggregate = AccountAggregate.create(
            account_id="acc-002",
            name="Tech Startup",
            industry="Software",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.name == "Tech Startup"
        assert aggregate.website is None

    def test_create_account_generates_domain_event(self) -> None:
        """Test that account creation generates AccountCreated event."""
        actor = {
            "user_id": "user-456",
            "role": "sales",
            "account_id": None,
            "client_id": None,
        }

        aggregate = AccountAggregate.create(
            account_id="acc-003",
            name="Global Enterprises",
            industry="Manufacturing",
            website="https://globalent.com",
            actor=actor,
            correlation_id="corr-456",
        )

        events = aggregate.uncommitted_events
        assert len(events) == 1

        event = events[0]
        assert event["type"] == "AccountCreated"
        assert event["data"]["account_id"] == "acc-003"
        assert event["data"]["name"] == "Global Enterprises"
        assert event["data"]["industry"] == "Manufacturing"
        assert event["data"]["website"] == "https://globalent.com"
        assert event["data"]["owner_id"] == "user-456"
        assert event["topic"] == "crm.accounts"

    def test_create_account_event_has_correlation_id(self) -> None:
        """Test that event includes correlation_id in metadata."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-004",
            name="Test Corp",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id="custom-corr-id",
        )

        event = aggregate.uncommitted_events[0]
        assert event["meta"]["correlation_id"] == "custom-corr-id"

    def test_create_account_generates_correlation_id_if_none(self) -> None:
        """Test that correlation_id is auto-generated if not provided."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-005",
            name="Auto Corr Corp",
            industry="Finance",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        event = aggregate.uncommitted_events[0]
        assert event["meta"]["correlation_id"].startswith("corr_")

    def test_create_account_event_metadata_structure(self) -> None:
        """Test that event metadata has correct structure."""
        actor = {
            "user_id": "user-789",
            "role": "manager",
            "account_id": "parent-acc",
            "client_id": "client-123",
        }

        aggregate = AccountAggregate.create(
            account_id="acc-006",
            name="Metadata Test",
            industry="Consulting",
            website=None,
            actor=actor,
            correlation_id="meta-corr",
        )

        event = aggregate.uncommitted_events[0]
        meta = event["meta"]

        assert meta["account_id"] == "acc-006"
        assert meta["privacy"] == "internal"
        assert meta["correlation_id"] == "meta-corr"
        assert meta["causation_id"] is None

    def test_create_account_event_has_actor_info(self) -> None:
        """Test that event includes actor information."""
        actor = {
            "user_id": "user-999",
            "role": "admin",
            "account_id": None,
            "client_id": None,
        }

        aggregate = AccountAggregate.create(
            account_id="acc-007",
            name="Actor Test",
            industry="Retail",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        event = aggregate.uncommitted_events[0]
        assert event["actor"]["user_id"] == "user-999"
        assert event["actor"]["role"] == "admin"


class TestAccountAggregateContactManagement:
    """Test account primary contact management."""

    def test_update_primary_contact_with_valid_email(self) -> None:
        """Test updating primary contact with valid email."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-100",
            name="Contact Test Corp",
            industry="Services",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        # Update primary contact
        aggregate.update_primary_contact(
            email="contact@example.com",
            actor=actor,
            correlation_id="contact-corr",
        )

        assert aggregate.primary_contact is not None
        assert aggregate.primary_contact.value == "contact@example.com"
        assert aggregate.version == 2

    def test_update_primary_contact_generates_event(self) -> None:
        """Test that updating contact generates AccountContactUpdated event."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-101",
            name="Event Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        aggregate.update_primary_contact(
            email="john@acme.com",
            actor=actor,
            correlation_id="update-corr",
        )

        events = aggregate.uncommitted_events
        assert len(events) == 2

        contact_event = events[1]
        assert contact_event["type"] == "AccountContactUpdated"
        assert contact_event["data"]["account_id"] == "acc-101"
        assert contact_event["data"]["email"] == "john@acme.com"
        assert contact_event["topic"] == "crm.accounts"

    def test_update_primary_contact_validates_email(self) -> None:
        """Test that invalid email is rejected."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-102",
            name="Validation Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        with pytest.raises(DomainValidationError, match="Invalid email address"):
            aggregate.update_primary_contact(
                email="not-an-email",
                actor=actor,
                correlation_id=None,
            )

    def test_update_primary_contact_normalizes_email(self) -> None:
        """Test that email is normalized (lowercase, trimmed)."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-103",
            name="Normalization Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        aggregate.update_primary_contact(
            email="  JOHN.DOE@EXAMPLE.COM  ",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.primary_contact is not None
        assert aggregate.primary_contact.value == "john.doe@example.com"

    def test_update_primary_contact_multiple_times(self) -> None:
        """Test updating contact multiple times."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-104",
            name="Multi Update Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        # First update
        aggregate.update_primary_contact(
            email="first@example.com",
            actor=actor,
            correlation_id=None,
        )

        # Second update
        aggregate.update_primary_contact(
            email="second@example.com",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.primary_contact.value == "second@example.com"
        assert aggregate.version == 3
        assert len(aggregate.uncommitted_events) == 3


class TestAccountAggregateEventSourcing:
    """Test event sourcing and aggregate reconstitution."""

    def test_aggregate_from_history_with_single_event(self) -> None:
        """Test reconstituting aggregate from AccountCreated event."""
        events = [
            {
                "event_id": "evt_123",
                "type": "AccountCreated",
                "occurred_at": "2025-10-20T10:00:00Z",
                "aggregate": {
                    "type": "Account",
                    "id": "acc-200",
                    "version": 1,
                },
                "actor": {"user_id": "user-1", "role": "admin"},
                "data": {
                    "account_id": "acc-200",
                    "name": "Reconstituted Corp",
                    "industry": "Finance",
                    "website": "https://recon.com",
                    "owner_id": "user-1",
                },
                "meta": {
                    "account_id": "acc-200",
                    "privacy": "internal",
                    "correlation_id": "corr-123",
                    "causation_id": None,
                },
                "topic": "crm.accounts",
            }
        ]

        aggregate = AccountAggregate.from_history("acc-200", events)

        assert aggregate.id == "acc-200"
        assert aggregate.name == "Reconstituted Corp"
        assert aggregate.industry == "Finance"
        assert aggregate.website == "https://recon.com"
        assert aggregate.owner_id == "user-1"
        assert aggregate.version == 1
        assert len(aggregate.uncommitted_events) == 0

    def test_aggregate_from_history_with_multiple_events(self) -> None:
        """Test reconstituting aggregate from event stream."""
        events = [
            {
                "event_id": "evt_1",
                "type": "AccountCreated",
                "occurred_at": "2025-10-20T10:00:00Z",
                "aggregate": {"type": "Account", "id": "acc-201", "version": 1},
                "actor": {"user_id": "user-1", "role": "admin"},
                "data": {
                    "account_id": "acc-201",
                    "name": "Multi Event Corp",
                    "industry": "Tech",
                    "website": None,
                },
                "meta": {
                    "account_id": "acc-201",
                    "privacy": "internal",
                    "correlation_id": "corr-1",
                    "causation_id": None,
                },
                "topic": "crm.accounts",
            },
            {
                "event_id": "evt_2",
                "type": "AccountContactUpdated",
                "occurred_at": "2025-10-20T11:00:00Z",
                "aggregate": {"type": "Account", "id": "acc-201", "version": 2},
                "actor": {"user_id": "user-1", "role": "admin"},
                "data": {
                    "account_id": "acc-201",
                    "email": "info@multievent.com",
                },
                "meta": {
                    "account_id": "acc-201",
                    "privacy": "internal",
                    "correlation_id": "corr-2",
                    "causation_id": None,
                },
                "topic": "crm.accounts",
            },
        ]

        aggregate = AccountAggregate.from_history("acc-201", events)

        assert aggregate.id == "acc-201"
        assert aggregate.name == "Multi Event Corp"
        assert aggregate.industry == "Tech"
        assert aggregate.primary_contact is not None
        assert aggregate.primary_contact.value == "info@multievent.com"
        assert aggregate.version == 2
        assert len(aggregate.uncommitted_events) == 0

    def test_aggregate_mark_events_committed(self) -> None:
        """Test that marking events as committed clears uncommitted list."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-202",
            name="Commit Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        assert len(aggregate.uncommitted_events) == 1

        aggregate.mark_events_committed()

        assert len(aggregate.uncommitted_events) == 0


class TestAccountAggregateInvariants:
    """Test domain invariants and business rules."""

    def test_account_id_is_immutable(self) -> None:
        """Test that account ID cannot be changed after creation."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-300",
            name="Immutable Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        original_id = aggregate.id

        # Attempt to modify (should fail or have no effect)
        with pytest.raises(AttributeError):
            aggregate.id = "acc-999"  # type: ignore

        # ID should remain unchanged
        assert aggregate.id == original_id

    def test_account_aggregate_type_is_correct(self) -> None:
        """Test that aggregate_type is set correctly."""
        assert AccountAggregate.aggregate_type == "Account"

    def test_account_starts_with_no_primary_contact(self) -> None:
        """Test that new account has no primary contact initially."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-301",
            name="Initial State Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.primary_contact is None

    def test_account_version_increments_with_each_event(self) -> None:
        """Test that version increments with each domain event."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-302",
            name="Version Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.version == 1

        aggregate.update_primary_contact(
            email="test@example.com",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.version == 2

        aggregate.update_primary_contact(
            email="new@example.com",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.version == 3


class TestAccountAggregateEventStructure:
    """Test domain event structure and metadata."""

    def test_account_created_event_has_event_id(self) -> None:
        """Test that events have unique event IDs."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-400",
            name="Event ID Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        event = aggregate.uncommitted_events[0]
        assert "event_id" in event
        assert event["event_id"].startswith("evt_")

    def test_account_event_has_occurred_at_timestamp(self) -> None:
        """Test that events have occurred_at timestamp."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-401",
            name="Timestamp Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        event = aggregate.uncommitted_events[0]
        assert "occurred_at" in event
        assert event["occurred_at"]  # Should be a valid timestamp

    def test_account_event_aggregate_metadata(self) -> None:
        """Test that event contains aggregate metadata."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-402",
            name="Aggregate Meta Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        event = aggregate.uncommitted_events[0]
        assert event["aggregate"]["type"] == "Account"
        assert event["aggregate"]["id"] == "acc-402"
        assert event["aggregate"]["version"] == 1

    def test_multiple_uncommitted_events(self) -> None:
        """Test that uncommitted events accumulate correctly."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-403",
            name="Multi Event Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        aggregate.update_primary_contact(
            email="first@example.com",
            actor=actor,
            correlation_id=None,
        )

        aggregate.update_primary_contact(
            email="second@example.com",
            actor=actor,
            correlation_id=None,
        )

        events = aggregate.uncommitted_events
        assert len(events) == 3
        assert events[0]["type"] == "AccountCreated"
        assert events[1]["type"] == "AccountContactUpdated"
        assert events[2]["type"] == "AccountContactUpdated"


class TestAccountAggregateEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_create_account_with_very_long_name(self) -> None:
        """Test account with long name (should be handled by adapter validation)."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        long_name = "A" * 500

        aggregate = AccountAggregate.create(
            account_id="acc-500",
            name=long_name,
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.name == long_name

    def test_update_contact_with_various_email_formats(self) -> None:
        """Test updating contact with different valid email formats."""
        actor = {"user_id": "user-1", "role": "admin", "account_id": None, "client_id": None}

        aggregate = AccountAggregate.create(
            account_id="acc-501",
            name="Email Format Test",
            industry="Tech",
            website=None,
            actor=actor,
            correlation_id=None,
        )

        # Test various valid email formats
        valid_emails = [
            "simple@example.com",
            "first.last@example.com",
            "user+tag@example.co.uk",
            "admin@sub.domain.example.com",
        ]

        for email in valid_emails:
            aggregate.update_primary_contact(
                email=email,
                actor=actor,
                correlation_id=None,
            )
            assert aggregate.primary_contact.value == email.strip().lower()
