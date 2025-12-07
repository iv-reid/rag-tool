"""Account aggregate tests covering contact updates and validation."""

import pytest

from libs.domain.exceptions import DomainValidationError
from services.api_command.domain.aggregates.account import AccountAggregate
from services.api_command.domain.repositories import AccountRepository


@pytest.mark.asyncio
async def test_create_and_update_contact(event_store, actor_factory):
    repo = AccountRepository(event_store)
    actor = actor_factory("admin", account_id="acct-1")

    account = AccountAggregate.create(
        "acct-1",
        name="Acme Corp",
        industry="Technology",
        website="https://acme.example",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(account)

    reloaded = await repo.get("acct-1")
    reloaded.update_primary_contact("owner@acme.example", actor=actor, correlation_id=None)
    await repo.save(reloaded)

    assert reloaded.primary_contact is not None
    assert reloaded.primary_contact.value == "owner@acme.example"


@pytest.mark.asyncio
async def test_update_contact_validates_email(event_store, actor_factory):
    repo = AccountRepository(event_store)
    actor = actor_factory("admin", account_id="acct-2")

    account = AccountAggregate.create(
        "acct-2",
        name="Example Co",
        industry="Finance",
        website=None,
        actor=actor,
        correlation_id=None,
    )

    with pytest.raises(DomainValidationError):
        account.update_primary_contact("not-an-email", actor=actor, correlation_id=None)


@pytest.mark.asyncio
async def test_update_details_changes_fields(event_store, actor_factory):
    repo = AccountRepository(event_store)
    actor = actor_factory("admin", account_id="acct-3")

    aggregate = AccountAggregate.create(
        "acct-3",
        name="Original",
        industry="Tech",
        website="https://original.example",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(aggregate)

    loaded = await repo.get("acct-3")
    loaded.update_details(
        name="Updated",
        industry="Services",
        website="https://updated.example",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    reloaded = await repo.get("acct-3")
    assert reloaded.name == "Updated"
    assert reloaded.industry == "Services"
    assert reloaded.website == "https://updated.example"


@pytest.mark.asyncio
async def test_archive_account_sets_status(event_store, actor_factory):
    repo = AccountRepository(event_store)
    actor = actor_factory("admin", account_id="acct-4")

    aggregate = AccountAggregate.create(
        "acct-4",
        name="Archive Me",
        industry="Finance",
        website=None,
        actor=actor,
        correlation_id=None,
    )
    await repo.save(aggregate)

    loaded = await repo.get("acct-4")
    loaded.archive(actor=actor, correlation_id=None)
    await repo.save(loaded)

    reloaded = await repo.get("acct-4")
    assert reloaded.status == "archived"


@pytest.mark.asyncio
async def test_transfer_ownership_updates_owner(event_store, actor_factory):
    repo = AccountRepository(event_store)
    actor = actor_factory("admin", account_id="acct-5")

    aggregate = AccountAggregate.create(
        "acct-5",
        name="Ownership",
        industry="Consulting",
        website=None,
        actor=actor,
        correlation_id=None,
    )
    await repo.save(aggregate)

    loaded = await repo.get("acct-5")
    loaded.transfer_ownership(
        new_owner_id="user-new-owner",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    reloaded = await repo.get("acct-5")
    assert reloaded.owner_id == "user-new-owner"
