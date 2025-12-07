"""Account aggregate implementing business rules for account creation."""

from __future__ import annotations

from libs.domain.aggregate import AggregateRoot
from libs.domain.value_objects import Email
from libs.domain.exceptions import DomainValidationError


class AccountAggregate(AggregateRoot):
    aggregate_type = "Account"

    def __init__(self, aggregate_id: str, version: int = 0) -> None:
        super().__init__(aggregate_id, version)
        self.name: str | None = None
        self.industry: str | None = None
        self.website: str | None = None
        self.primary_contact: Email | None = None
        self.owner_id: str | None = None
        self.status: str = "active"

    @classmethod
    def create(
        cls,
        account_id: str,
        *,
        name: str,
        industry: str,
        website: str | None,
        actor: dict,
        correlation_id: str | None,
    ) -> "AccountAggregate":
        aggregate = cls(account_id)
        meta = {
            "account_id": account_id,
            "privacy": "internal",
            "correlation_id": correlation_id or aggregate._generate_correlation(),
            "causation_id": None,
        }

        aggregate._raise_event(
            event_type="AccountCreated",
            data={
                "account_id": account_id,
                "name": name,
                "industry": industry,
                "website": website,
                "owner_id": actor.get("user_id"),
            },
            meta=meta,
            actor=actor,
            topic="crm.accounts",
        )
        return aggregate

    def _apply_account_created(self, event: dict) -> None:
        self.name = event["data"]["name"]
        self.industry = event["data"]["industry"]
        self.website = event["data"].get("website")
        self.owner_id = event["data"].get("owner_id")
        self.status = "active"

    def update_primary_contact(self, email: str, actor: dict, correlation_id: str | None) -> None:
        contact = Email(email)
        meta = {
            "account_id": self.id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }
        self._raise_event(
            event_type="AccountContactUpdated",
            data={"account_id": self.id, "email": contact.value},
            meta=meta,
            actor=actor,
            topic="crm.accounts",
        )

    def _apply_account_contact_updated(self, event: dict) -> None:
        self.primary_contact = Email(event["data"]["email"])

    def update_details(
        self,
        *,
        name: str | None,
        industry: str | None,
        website: str | None,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        if self.status == "archived":
            raise DomainValidationError("Archived accounts cannot be updated")
        new_name = name if name is not None else self.name
        new_industry = industry if industry is not None else self.industry
        new_website = website if website is not None else self.website

        if not new_name or not new_name.strip():
            raise DomainValidationError("Account name cannot be empty")

        if (new_name == self.name and new_industry == self.industry and new_website == self.website):
            raise DomainValidationError("No changes supplied for account update")

        meta = {
            "account_id": self.id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="AccountUpdated",
            data={
                "account_id": self.id,
                "name": new_name,
                "industry": new_industry,
                "website": new_website,
            },
            meta=meta,
            actor=actor,
            topic="crm.accounts",
        )

    def archive(
        self,
        *,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        if self.status == "archived":
            raise DomainValidationError("Account already archived")

        meta = {
            "account_id": self.id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="AccountArchived",
            data={"account_id": self.id},
            meta=meta,
            actor=actor,
            topic="crm.accounts",
        )

    def transfer_ownership(
        self,
        *,
        new_owner_id: str,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        if self.status == "archived":
            raise DomainValidationError("Archived accounts cannot transfer ownership")
        if not new_owner_id or not new_owner_id.strip():
            raise DomainValidationError("New owner id is required")
        if self.owner_id == new_owner_id:
            raise DomainValidationError("Account already assigned to this owner")

        meta = {
            "account_id": self.id,
            "privacy": "internal",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="AccountOwnershipTransferred",
            data={
                "account_id": self.id,
                "previous_owner": self.owner_id,
                "new_owner": new_owner_id,
            },
            meta=meta,
            actor=actor,
            topic="crm.accounts",
        )

    def _apply_account_updated(self, event: dict) -> None:
        data = event["data"]
        self.name = data["name"]
        self.industry = data["industry"]
        self.website = data.get("website")

    def _apply_account_archived(self, event: dict) -> None:
        self.status = "archived"

    def _apply_account_ownership_transferred(self, event: dict) -> None:
        self.owner_id = event["data"].get("new_owner")
