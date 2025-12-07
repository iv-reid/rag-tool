import asyncio
import pytest

from libs.domain.aggregate import AggregateRoot, EventSourcedRepository
from libs.domain.exceptions import AggregateNotFound, ConcurrencyError


class DummyAggregate(AggregateRoot):
    aggregate_type = "Dummy"

    def __init__(self, aggregate_id: str, version: int = 0) -> None:
        super().__init__(aggregate_id, version)
        self.value = 0

    @classmethod
    def create(cls, aggregate_id: str) -> "DummyAggregate":
        aggregate = cls(aggregate_id)
        aggregate._raise_event(
            event_type="DummyCreated",
            data={"value": 1},
            meta={},
            actor={},
            topic="dummy",
        )
        return aggregate

    def increment(self) -> None:
        self._raise_event(
            event_type="DummyIncremented",
            data={},
            meta={},
            actor={},
            topic="dummy",
        )

    def _apply_dummy_created(self, event):
        self.value = event["data"]["value"]

    def _apply_dummy_incremented(self, event):
        self.value += 1


class InMemoryEventStore:
    def __init__(self):
        self.events = {}

    async def append(self, topic, event):
        aggregate_id = event["aggregate"]["id"]
        self.events.setdefault(aggregate_id, []).append(event)

    async def load_events(self, aggregate_id):
        return self.events.get(aggregate_id, [])


@pytest.mark.asyncio
async def test_repository_save_and_get_roundtrip():
    store = InMemoryEventStore()
    repo = EventSourcedRepository(store, DummyAggregate)

    aggregate = DummyAggregate.create("agg-1")
    await repo.save(aggregate)

    reloaded = await repo.get("agg-1")
    assert reloaded.value == 1


@pytest.mark.asyncio
async def test_repository_get_missing_raises():
    store = InMemoryEventStore()
    repo = EventSourcedRepository(store, DummyAggregate)

    with pytest.raises(AggregateNotFound):
        await repo.get("missing")


@pytest.mark.asyncio
async def test_save_with_concurrency_conflict():
    store = InMemoryEventStore()
    repo = EventSourcedRepository(store, DummyAggregate)

    aggregate = DummyAggregate.create("agg-2")
    await repo.save(aggregate)

    aggregate.increment()
    with pytest.raises(ConcurrencyError):
        await repo.save_with_concurrency(aggregate, expected_version=0)


@pytest.mark.asyncio
async def test_mark_events_committed_after_save():
    store = InMemoryEventStore()
    repo = EventSourcedRepository(store, DummyAggregate)

    aggregate = DummyAggregate.create("agg-3")
    await repo.save(aggregate)

    assert not aggregate.uncommitted_events
