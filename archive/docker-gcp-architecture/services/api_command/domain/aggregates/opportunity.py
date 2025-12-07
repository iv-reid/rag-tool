"""Opportunity aggregate enforcing pipeline business rules."""

from __future__ import annotations

from datetime import datetime
from typing import ClassVar

from libs.domain.aggregate import AggregateRoot
from libs.domain.value_objects import Money, Percentage, Email
from libs.domain.exceptions import DomainValidationError

from ..exceptions import StageTransitionError


class OpportunityAggregate(AggregateRoot):
    aggregate_type = "Opportunity"

    STAGE_ORDER: ClassVar[list[str]] = [
        "Prospecting",
        "Qualified",
        "Proposal",
        "Negotiation",
        "Won",
        "Lost",
    ]

    def __init__(self, aggregate_id: str, version: int = 0) -> None:
        super().__init__(aggregate_id, version)
        self.account_id: str | None = None
        self.name: str | None = None
        self.amount: Money | None = None
        self.stage: str = "Prospecting"
        self.probability: Percentage = Percentage(0)
        self.last_stage_change: datetime | None = None
        self.created_by: str | None = None
        self.stakeholders: set[str] = set()

    @classmethod
    def create(
        cls,
        opportunity_id: str,
        *,
        account_id: str,
        name: str,
        amount: Money,
        stage: str,
        probability: Percentage,
        actor: dict,
        correlation_id: str | None,
    ) -> "OpportunityAggregate":
        if stage not in cls.STAGE_ORDER:
            raise DomainValidationError(f"Unknown opportunity stage '{stage}'")

        expected_stage = cls.STAGE_ORDER[0]
        if stage != expected_stage:
            raise StageTransitionError(
                f"Initial stage must be '{expected_stage}', received '{stage}'"
            )

        aggregate = cls(opportunity_id)
        meta = {
            "account_id": account_id,
            "privacy": "internal",
            "correlation_id": correlation_id or aggregate._generate_correlation(),
            "causation_id": None,
        }

        aggregate._raise_event(
            event_type="OpportunityCreated",
            data={
                "opportunity_id": opportunity_id,
                "account_id": account_id,
                "name": name,
                "amount": float(amount.amount),
                "currency": amount.currency,
                "stage": stage,
                "probability": float(probability.value),
                "created_by": actor.get("user_id"),
            },
            meta=meta,
            actor=actor,
            topic="crm.opportunities",
        )
        return aggregate

    def advance_stage(
        self,
        *,
        new_stage: str,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        if new_stage not in self.STAGE_ORDER:
            raise StageTransitionError(f"Unknown stage '{new_stage}'")

        current_index = self.STAGE_ORDER.index(self.stage)
        new_index = self.STAGE_ORDER.index(new_stage)

        if new_stage == self.stage:
            raise StageTransitionError("Stage is already set to the requested value")

        if self.stage == "Lost" or self.stage == "Won":
            raise StageTransitionError("Closed opportunities cannot change stage")

        if new_stage == "Won" and self.stage != "Negotiation":
            raise StageTransitionError("Opportunity must be in Negotiation before Won")

        if new_stage == "Lost" and new_index <= current_index:
            # Allow falling to Lost from any stage
            pass
        elif new_index != current_index + 1:
            raise StageTransitionError(
                f"Stage must progress sequentially (current: {self.stage}, new: {new_stage})"
            )

        meta = {
            "account_id": self.account_id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        probability_map = {
            "Prospecting": 10,
            "Qualified": 30,
            "Proposal": 50,
            "Negotiation": 70,
            "Won": 100,
            "Lost": 0,
        }
        new_probability = probability_map.get(new_stage, self.probability.value)

        self._raise_event(
            event_type="StageChanged",
            data={
                "new_stage": new_stage,
                "probability": float(new_probability),
            },
            meta=meta,
            actor=actor,
            topic="crm.opportunities",
        )

    def update_amount(
        self,
        *,
        amount: Money,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        if amount.amount <= 0:
            raise DomainValidationError("Opportunity amount must be positive")
        if self.amount and self.amount.amount == amount.amount and self.amount.currency == amount.currency:
            raise DomainValidationError("Opportunity amount unchanged")

        meta = {
            "account_id": self.account_id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="OpportunityAmountUpdated",
            data={
                "opportunity_id": self.id,
                "amount": float(amount.amount),
                "currency": amount.currency,
            },
            meta=meta,
            actor=actor,
            topic="crm.opportunities",
        )

    def add_stakeholder(
        self,
        email: str,
        *,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        stakeholder_email = Email(email).value
        if stakeholder_email in self.stakeholders:
            raise DomainValidationError("Stakeholder already added")

        meta = {
            "account_id": self.account_id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="OpportunityStakeholderAdded",
            data={
                "opportunity_id": self.id,
                "email": stakeholder_email,
            },
            meta=meta,
            actor=actor,
            topic="crm.opportunities",
        )

    def remove_stakeholder(
        self,
        email: str,
        *,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        stakeholder_email = Email(email).value
        if stakeholder_email not in self.stakeholders:
            raise DomainValidationError("Stakeholder not associated with opportunity")

        meta = {
            "account_id": self.account_id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="OpportunityStakeholderRemoved",
            data={
                "opportunity_id": self.id,
                "email": stakeholder_email,
            },
            meta=meta,
            actor=actor,
            topic="crm.opportunities",
        )

    def _apply_opportunity_created(self, event: dict) -> None:
        data = event["data"]
        self.account_id = data["account_id"]
        self.name = data["name"]
        currency = data.get("currency", "USD")
        self.amount = Money(data["amount"], currency)
        self.stage = data["stage"]
        self.probability = Percentage(data["probability"])
        self.last_stage_change = datetime.fromisoformat(event["occurred_at"])
        self.created_by = data.get("created_by")
        self.stakeholders = set()

    def _apply_stage_changed(self, event: dict) -> None:
        self.stage = event["data"]["new_stage"]
        self.last_stage_change = datetime.fromisoformat(event["occurred_at"])
        probability = event["data"].get("probability")
        if probability is not None:
            self.probability = Percentage(probability)

    def _apply_opportunity_amount_updated(self, event: dict) -> None:
        data = event["data"]
        self.amount = Money(data["amount"], data.get("currency", "USD"))

    def _apply_opportunity_stakeholder_added(self, event: dict) -> None:
        email = event["data"].get("email")
        if email:
            self.stakeholders.add(email)

    def _apply_opportunity_stakeholder_removed(self, event: dict) -> None:
        email = event["data"].get("email")
        if email and email in self.stakeholders:
            self.stakeholders.remove(email)
