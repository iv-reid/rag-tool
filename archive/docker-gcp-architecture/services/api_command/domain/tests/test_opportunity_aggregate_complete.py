"""
Complete tests for OpportunityAggregate following Clean Architecture.

Tests verify:
- Opportunity lifecycle
- Stage transitions
- Win/loss logic
- Domain events
- Business rules
"""

import pytest
from decimal import Decimal
from typing import Any
from services.api_command.domain.aggregates.opportunity import OpportunityAggregate
from services.api_command.domain.exceptions import StageTransitionError
from libs.domain.value_objects import Money, Percentage
from libs.domain.exceptions import DomainValidationError


class TestOpportunityAggregateCreation:
    """Test opportunity creation and business rules."""

    def test_create_opportunity_with_valid_data(self) -> None:
        """Test creating opportunity with valid data."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-001",
            account_id="acc-100",
            name="Enterprise License Deal",
            amount=Money(Decimal("50000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id="corr-1",
        )

        assert aggregate.id == "opp-001"
        assert aggregate.account_id == "acc-100"
        assert aggregate.name == "Enterprise License Deal"
        assert aggregate.amount == Money(Decimal("50000"), "USD")
        assert aggregate.stage == "Prospecting"
        assert aggregate.probability == Percentage(Decimal("10"))
        assert aggregate.created_by == "user-1"
        assert aggregate.stakeholders == set()

    def test_create_opportunity_must_start_in_prospecting(self) -> None:
        """Test domain rule: opportunity must start in Prospecting stage."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        with pytest.raises(StageTransitionError, match="Initial stage must be"):
            OpportunityAggregate.create(
                opportunity_id="opp-002",
                account_id="acc-100",
                name="Invalid Stage Start",
                amount=Money(Decimal("10000"), "USD"),
                stage="Negotiation",
                probability=Percentage(Decimal("50")),
                actor=actor,
                correlation_id=None,
            )

    def test_create_opportunity_with_unknown_stage_rejected(self) -> None:
        """Test that unknown stage is rejected."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        with pytest.raises(DomainValidationError, match="Unknown opportunity stage"):
            OpportunityAggregate.create(
                opportunity_id="opp-003",
                account_id="acc-100",
                name="Unknown Stage",
                amount=Money(Decimal("5000"), "USD"),
                stage="InvalidStage",
                probability=Percentage(Decimal("0")),
                actor=actor,
                correlation_id=None,
            )

    def test_create_opportunity_generates_domain_event(self) -> None:
        """Test that creation generates OpportunityCreated event."""
        actor = {"user_id": "user-2", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-004",
            account_id="acc-200",
            name="Cloud Migration Project",
            amount=Money(Decimal("75000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id="corr-2",
        )

        events = aggregate.uncommitted_events
        assert len(events) == 1

        event = events[0]
        assert event["type"] == "OpportunityCreated"
        assert event["data"]["opportunity_id"] == "opp-004"
        assert event["data"]["account_id"] == "acc-200"
        assert event["data"]["name"] == "Cloud Migration Project"
        assert event["data"]["amount"] == 75000.00
        assert event["data"]["currency"] == "USD"
        assert event["data"]["stage"] == "Prospecting"
        assert event["data"]["probability"] == 10.0
        assert event["data"]["created_by"] == "user-2"
        assert event["topic"] == "crm.opportunities"


class TestOpportunityAggregateStageTransitions:
    """Test stage transition rules and business logic."""

    def test_advance_stage_from_prospecting_to_qualified(self) -> None:
        """Test advancing from Prospecting to Qualified."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-100",
            account_id="acc-100",
            name="Test Opportunity",
            amount=Money(Decimal("20000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        aggregate.advance_stage(
            new_stage="Qualified",
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.stage == "Qualified"
        assert aggregate.probability == Percentage(30)
        assert aggregate.version == 2

    def test_advance_stage_full_pipeline(self) -> None:
        """Test advancing through full sales pipeline."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-101",
            account_id="acc-100",
            name="Full Pipeline Test",
            amount=Money(Decimal("30000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        # Prospecting -> Qualified
        aggregate.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)
        assert aggregate.stage == "Qualified"

        # Qualified -> Proposal
        aggregate.advance_stage(new_stage="Proposal", actor=actor, correlation_id=None)
        assert aggregate.stage == "Proposal"

        # Proposal -> Negotiation
        aggregate.advance_stage(new_stage="Negotiation", actor=actor, correlation_id=None)
        assert aggregate.stage == "Negotiation"
        assert aggregate.probability == Percentage(70)

        # Negotiation -> Won
        aggregate.advance_stage(new_stage="Won", actor=actor, correlation_id=None)
        assert aggregate.stage == "Won"
        assert aggregate.probability == Percentage(100)

        assert aggregate.version == 5

    def test_cannot_skip_stages(self) -> None:
        """Test domain rule: must progress sequentially."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-102",
            account_id="acc-100",
            name="Skip Test",
            amount=Money(Decimal("10000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        with pytest.raises(StageTransitionError, match="Stage must progress sequentially"):
            aggregate.advance_stage(new_stage="Negotiation", actor=actor, correlation_id=None)

    def test_cannot_advance_to_won_from_non_negotiation(self) -> None:
        """Test domain rule: can only win from Negotiation stage."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-103",
            account_id="acc-100",
            name="Win Rule Test",
            amount=Money(Decimal("15000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        aggregate.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)

        with pytest.raises(StageTransitionError, match="Opportunity must be in Negotiation before Won"):
            aggregate.advance_stage(new_stage="Won", actor=actor, correlation_id=None)

    def test_can_lose_from_any_stage(self) -> None:
        """Test that opportunity can be marked Lost from any stage."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-104",
            account_id="acc-100",
            name="Loss Test",
            amount=Money(Decimal("5000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        aggregate.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)

        # Can lose from Qualified
        aggregate.advance_stage(new_stage="Lost", actor=actor, correlation_id=None)

        assert aggregate.stage == "Lost"

    def test_cannot_change_stage_if_won(self) -> None:
        """Test domain rule: Won opportunities cannot change stage."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-105",
            account_id="acc-100",
            name="Won Test",
            amount=Money(Decimal("25000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        # Progress to Won
        aggregate.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)
        aggregate.advance_stage(new_stage="Proposal", actor=actor, correlation_id=None)
        aggregate.advance_stage(new_stage="Negotiation", actor=actor, correlation_id=None)
        aggregate.advance_stage(new_stage="Won", actor=actor, correlation_id=None)

        # Try to change after Won
        with pytest.raises(StageTransitionError, match="Closed opportunities cannot change stage"):
            aggregate.advance_stage(new_stage="Lost", actor=actor, correlation_id=None)

    def test_cannot_change_stage_if_lost(self) -> None:
        """Test domain rule: Lost opportunities cannot change stage."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-106",
            account_id="acc-100",
            name="Lost Test",
            amount=Money(Decimal("15000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        aggregate.advance_stage(new_stage="Lost", actor=actor, correlation_id=None)

        with pytest.raises(StageTransitionError, match="Closed opportunities cannot change stage"):
            aggregate.advance_stage(new_stage="Prospecting", actor=actor, correlation_id=None)

    def test_cannot_set_stage_to_same_value(self) -> None:
        """Test that setting stage to current value is rejected."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-107",
            account_id="acc-100",
            name="Same Stage Test",
            amount=Money(Decimal("10000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        with pytest.raises(StageTransitionError, match="Stage is already set"):
            aggregate.advance_stage(new_stage="Prospecting", actor=actor, correlation_id=None)

    def test_stage_change_generates_domain_event(self) -> None:
        """Test that stage change generates StageChanged event."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-108",
            account_id="acc-100",
            name="Event Test",
            amount=Money(Decimal("20000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        aggregate.advance_stage(new_stage="Qualified", actor=actor, correlation_id="stage-corr")

        events = aggregate.uncommitted_events
        assert len(events) == 2

        stage_event = events[1]
        assert stage_event["type"] == "StageChanged"
        assert stage_event["data"]["new_stage"] == "Qualified"
        assert stage_event["data"]["probability"] == 30.0
        assert stage_event["topic"] == "crm.opportunities"


class TestOpportunityEnhancements:
    """Tests for additional opportunity aggregate behaviours."""

    def _actor(self) -> dict[str, Any]:
        return {
            "user_id": "user-enh",
            "role": "sales",
            "account_id": "acc-200",
            "client_id": None,
        }

    def _aggregate(self) -> OpportunityAggregate:
        actor = self._actor()
        return OpportunityAggregate.create(
            opportunity_id="opp-enh",
            account_id="acc-200",
            name="Enhancement",
            amount=Money(Decimal("10000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

    def test_update_amount_generates_event(self) -> None:
        aggregate = self._aggregate()
        actor = self._actor()

        aggregate.update_amount(
            amount=Money(Decimal("12000"), "USD"),
            actor=actor,
            correlation_id=None,
        )

        event = aggregate.uncommitted_events[-1]
        assert event["type"] == "OpportunityAmountUpdated"
        assert event["data"]["amount"] == 12000.0
        assert aggregate.amount == Money(Decimal("12000"), "USD")

    def test_add_and_remove_stakeholder(self) -> None:
        aggregate = self._aggregate()
        actor = self._actor()

        aggregate.add_stakeholder(
            "stakeholder@example.com",
            actor=actor,
            correlation_id=None,
        )
        assert "stakeholder@example.com" in aggregate.stakeholders

        aggregate.remove_stakeholder(
            "stakeholder@example.com",
            actor=actor,
            correlation_id=None,
        )
        assert "stakeholder@example.com" not in aggregate.stakeholders


class TestOpportunityAggregateEventSourcing:
    """Test event sourcing and aggregate reconstitution."""

    def test_aggregate_from_history(self) -> None:
        """Test reconstituting aggregate from event stream."""
        events = [
            {
                "event_id": "evt_1",
                "type": "OpportunityCreated",
                "occurred_at": "2025-10-20T10:00:00Z",
                "aggregate": {"type": "Opportunity", "id": "opp-200", "version": 1},
                "actor": {"user_id": "user-1", "role": "sales"},
                "data": {
                    "opportunity_id": "opp-200",
                    "account_id": "acc-500",
                    "name": "Historic Deal",
                    "amount": 40000.00,
                    "stage": "Prospecting",
                    "probability": 10.0,
                },
                "meta": {"account_id": "acc-500", "privacy": "internal", "correlation_id": "c1", "causation_id": None},
                "topic": "crm.opportunities",
            },
            {
                "event_id": "evt_2",
                "type": "StageChanged",
                "occurred_at": "2025-10-21T14:00:00Z",
                "aggregate": {"type": "Opportunity", "id": "opp-200", "version": 2},
                "actor": {"user_id": "user-1", "role": "sales"},
                "data": {"new_stage": "Qualified"},
                "meta": {"account_id": "acc-500", "privacy": "internal", "correlation_id": "c2", "causation_id": None},
                "topic": "crm.opportunities",
            },
            {
                "event_id": "evt_3",
                "type": "StageChanged",
                "occurred_at": "2025-10-25T16:00:00Z",
                "aggregate": {"type": "Opportunity", "id": "opp-200", "version": 3},
                "actor": {"user_id": "user-1", "role": "sales"},
                "data": {"new_stage": "Proposal"},
                "meta": {"account_id": "acc-500", "privacy": "internal", "correlation_id": "c3", "causation_id": None},
                "topic": "crm.opportunities",
            },
        ]

        aggregate = OpportunityAggregate.from_history("opp-200", events)

        assert aggregate.id == "opp-200"
        assert aggregate.account_id == "acc-500"
        assert aggregate.name == "Historic Deal"
        assert aggregate.amount == Money(Decimal("40000"), "USD")
        assert aggregate.stage == "Proposal"
        assert aggregate.version == 3

    def test_stage_order_constant(self) -> None:
        """Test that STAGE_ORDER is correct."""
        expected_stages = ["Prospecting", "Qualified", "Proposal", "Negotiation", "Won", "Lost"]
        assert OpportunityAggregate.STAGE_ORDER == expected_stages


class TestOpportunityAggregateBusinessRules:
    """Test business rules and invariants."""

    def test_opportunity_aggregate_type(self) -> None:
        """Test that aggregate_type is correct."""
        assert OpportunityAggregate.aggregate_type == "Opportunity"

    def test_opportunity_tracks_last_stage_change(self) -> None:
        """Test that last_stage_change is tracked."""
        actor = {"user_id": "user-1", "role": "sales", "account_id": "acc-1", "client_id": None}

        aggregate = OpportunityAggregate.create(
            opportunity_id="opp-300",
            account_id="acc-100",
            name="Timestamp Test",
            amount=Money(Decimal("10000"), "USD"),
            stage="Prospecting",
            probability=Percentage(Decimal("10")),
            actor=actor,
            correlation_id=None,
        )

        assert aggregate.last_stage_change is not None

        aggregate.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)

        # last_stage_change should update
        assert aggregate.last_stage_change is not None
