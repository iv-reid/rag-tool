"""Opportunity aggregate persistence and business rule tests."""

import pytest

from libs.domain.value_objects import Money, Percentage
from services.api_command.domain.aggregates.opportunity import OpportunityAggregate
from services.api_command.domain.exceptions import StageTransitionError
from services.api_command.domain.repositories import OpportunityRepository


@pytest.mark.asyncio
async def test_create_and_advance_stage(event_store, actor_factory):
    repo = OpportunityRepository(event_store)
    actor = actor_factory("manager")

    opportunity = OpportunityAggregate.create(
        "opp-1",
        account_id="acct",
        name="Website",
        amount=Money(50000, "USD"),
        stage="Prospecting",
        probability=Percentage(10),
        actor=actor,
        correlation_id=None,
    )
    await repo.save(opportunity)

    reloaded = await repo.get("opp-1")
    reloaded.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)
    await repo.save(reloaded)

    assert reloaded.stage == "Qualified"
    assert reloaded.probability == Percentage(30)


@pytest.mark.asyncio
async def test_invalid_stage_transition_raises(event_store, actor_factory):
    repo = OpportunityRepository(event_store)
    actor = actor_factory("manager")

    opportunity = OpportunityAggregate.create(
        "opp-2",
        account_id="acct",
        name="Website",
        amount=Money(50000, "USD"),
        stage="Prospecting",
        probability=Percentage(10),
        actor=actor,
        correlation_id=None,
    )
    await repo.save(opportunity)

    reloaded = await repo.get("opp-2")
    with pytest.raises(StageTransitionError):
        reloaded.advance_stage(new_stage="Won", actor=actor, correlation_id=None)


@pytest.mark.asyncio
async def test_cannot_repeat_or_skip_stage(event_store, actor_factory):
    repo = OpportunityRepository(event_store)
    actor = actor_factory("manager")

    opportunity = OpportunityAggregate.create(
        "opp-3",
        account_id="acct",
        name="Website",
        amount=Money(50000, "USD"),
        stage="Prospecting",
        probability=Percentage(10),
        actor=actor,
        correlation_id=None,
    )
    await repo.save(opportunity)

    loaded = await repo.get("opp-3")
    loaded.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)
    await repo.save(loaded)

    with pytest.raises(StageTransitionError):
        loaded.advance_stage(new_stage="Qualified", actor=actor, correlation_id=None)

    with pytest.raises(StageTransitionError):
        loaded.advance_stage(new_stage="Won", actor=actor, correlation_id=None)
