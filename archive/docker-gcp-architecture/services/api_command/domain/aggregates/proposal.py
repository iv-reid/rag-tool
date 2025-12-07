"""Proposal aggregate handling lifecycle transitions."""

from __future__ import annotations

from datetime import datetime

from libs.domain.aggregate import AggregateRoot
from libs.domain.exceptions import DomainValidationError

from ..exceptions import AuthorizationError


class ProposalAggregate(AggregateRoot):
    aggregate_type = "Proposal"

    def __init__(self, aggregate_id: str, version: int = 0) -> None:
        super().__init__(aggregate_id, version)
        self.opportunity_id: str | None = None
        self.title: str | None = None
        self.content: str | None = None
        self.status: str = "Draft"
        self.last_shared_at: datetime | None = None
        self.signed_at: datetime | None = None
        self.shared_with: list[str] = []

    @classmethod
    def draft(
        cls,
        proposal_id: str,
        *,
        opportunity_id: str,
        title: str,
        content: str,
        pricing: dict,
        actor: dict,
        correlation_id: str | None,
    ) -> "ProposalAggregate":
        if not content.strip():
            raise DomainValidationError("Proposal content cannot be empty")

        aggregate = cls(proposal_id)
        meta = {
            "account_id": actor.get("account_id"),
            "privacy": "confidential",
            "correlation_id": correlation_id or aggregate._generate_correlation(),
            "causation_id": None,
        }

        aggregate._raise_event(
            event_type="ProposalDrafted",
            data={
                "proposal_id": proposal_id,
                "opportunity_id": opportunity_id,
                "title": title,
                "content": content,
                "pricing": pricing,
            },
            meta=meta,
            actor=actor,
            topic="sales.proposals",
        )
        return aggregate

    def share(self, recipient_email: str, actor: dict, correlation_id: str | None) -> None:
        if self.status != "Draft":
            raise DomainValidationError("Only draft proposals can be shared")

        meta = {
            "account_id": actor.get("account_id"),
            "privacy": "confidential",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="ProposalShared",
            data={
                "proposal_id": self.id,
                "recipient_email": recipient_email,
                "shared_at": datetime.utcnow().isoformat() + "Z",
            },
            meta=meta,
            actor=actor,
            topic="sales.proposals",
        )

    def sign(self, signer_name: str, signature: str, actor: dict, correlation_id: str | None) -> None:
        if self.status != "Shared":
            raise DomainValidationError("Proposal must be shared before signing")

        meta = {
            "account_id": actor.get("account_id"),
            "privacy": "confidential",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="ProposalSigned",
            data={
                "proposal_id": self.id,
                "signer_name": signer_name,
                "signature": signature,
                "signed_at": datetime.utcnow().isoformat() + "Z",
            },
            meta=meta,
            actor=actor,
            topic="sales.proposals",
        )

    def _apply_proposal_drafted(self, event: dict) -> None:
        data = event["data"]
        self.opportunity_id = data["opportunity_id"]
        self.title = data["title"]
        self.content = data["content"]
        self.status = "Draft"
        self.shared_with = []

    def _apply_proposal_shared(self, event: dict) -> None:
        self.status = "Shared"
        self.last_shared_at = datetime.fromisoformat(event["data"]["shared_at"].replace("Z", "+00:00"))
        recipient = event["data"].get("recipient_email")
        if recipient and recipient not in self.shared_with:
            self.shared_with.append(recipient)

    def _apply_proposal_signed(self, event: dict) -> None:
        self.status = "Signed"
        self.signed_at = datetime.fromisoformat(event["data"]["signed_at"].replace("Z", "+00:00"))

    def _generate_correlation(self) -> str:
        from uuid import uuid4

        return f"corr_{uuid4().hex}"
