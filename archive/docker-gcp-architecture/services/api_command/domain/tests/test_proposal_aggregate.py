"""Proposal aggregate lifecycle tests."""

import pytest

from libs.domain.exceptions import DomainValidationError
from services.api_command.domain.aggregates.proposal import ProposalAggregate
from services.api_command.domain.repositories import ProposalRepository


def _draft(actor: dict[str, str], proposal_id: str) -> ProposalAggregate:
    proposal = ProposalAggregate.draft(
        proposal_id,
        opportunity_id="opp-123",
        title="New Project",
        content="Detailed scope of work",
        pricing={"subtotal": 1000, "tax": 0, "total": 1000},
        actor=actor,
        correlation_id=None,
    )
    return proposal


@pytest.mark.asyncio
async def test_draft_share_and_sign(event_store, actor_factory):
    repo = ProposalRepository(event_store)
    actor = actor_factory("sales")

    proposal = _draft(actor, "prop-1")
    await repo.save(proposal)

    loaded = await repo.get("prop-1")
    loaded.share("client@example.com", actor=actor, correlation_id=None)
    await repo.save(loaded)

    loaded = await repo.get("prop-1")
    loaded.sign("Client", "signature-data", actor=actor, correlation_id=None)
    await repo.save(loaded)

    assert loaded.status == "Signed"
    assert loaded.signed_at is not None


@pytest.mark.asyncio
async def test_cannot_share_non_draft(event_store, actor_factory):
    repo = ProposalRepository(event_store)
    actor = actor_factory("sales")

    proposal = _draft(actor, "prop-2")
    proposal.share("client@example.com", actor=actor, correlation_id=None)
    await repo.save(proposal)

    loaded = await repo.get("prop-2")
    with pytest.raises(DomainValidationError):
        loaded.share("client2@example.com", actor=actor, correlation_id=None)


@pytest.mark.asyncio
async def test_cannot_sign_before_share(event_store, actor_factory):
    repo = ProposalRepository(event_store)
    actor = actor_factory("sales")

    proposal = _draft(actor, "prop-3")
    await repo.save(proposal)

    loaded = await repo.get("prop-3")
    with pytest.raises(DomainValidationError):
        loaded.sign("Client", "sig", actor=actor, correlation_id=None)


def test_draft_requires_content(actor_factory):
    actor = actor_factory("sales")

    with pytest.raises(DomainValidationError):
        ProposalAggregate.draft(
            "prop-3",
            opportunity_id="opp",
            title="Empty",
            content="   ",
            pricing={"total": 100},
            actor=actor,
            correlation_id=None,
        )
