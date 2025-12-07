"""Tests for the durable EventStore implementation."""

import uuid
from datetime import datetime, timezone

import pytest

from services.api_command.infra.event_store import EventStore


class DummyProducer:
    """Test double that mimics the Kafka producer interface."""

    def __init__(self) -> None:
        self.published: list[tuple[str, dict, str | None]] = []

    def publish(self, topic: str, event: dict, partition_key: str | None = None) -> None:
        self.published.append((topic, event, partition_key))


def _sample_event(aggregate_id: str) -> dict:
    """Construct a minimal event envelope for testing."""
    return {
        "event_id": f"evt_{uuid.uuid4().hex}",
        "type": "AccountCreated",
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "aggregate": {
            "type": "Account",
            "id": aggregate_id,
            "version": 1,
        },
        "actor": {
            "user_id": str(uuid.uuid4()),
            "role": "admin",
        },
        "data": {
            "account_id": aggregate_id,
            "name": "Acme Corp",
            "industry": "Automation",
        },
        "meta": {
            "account_id": aggregate_id,
            "client_id": None,
            "privacy": "internal",
            "correlation_id": f"corr_{uuid.uuid4().hex}",
            "causation_id": None,
        },
    }


@pytest.mark.asyncio
async def test_events_persist_across_instances(tmp_path):
    """Events appended to the store should be reloadable after a restart."""
    aggregate_id = str(uuid.uuid4())
    db_path = tmp_path / "events.db"

    producer = DummyProducer()
    store = EventStore(producer, db_path=db_path)

    event = _sample_event(aggregate_id)
    await store.append("crm.accounts", event)
    await store.close()

    # Recreate the store to simulate service restart
    restarted_store = EventStore(DummyProducer(), db_path=db_path)
    events = await restarted_store.load_events(aggregate_id)

    assert len(events) == 1
    assert events[0]["event_id"] == event["event_id"]
    assert events[0]["aggregate"]["id"] == aggregate_id

    await restarted_store.close()


@pytest.mark.asyncio
async def test_append_publishes_to_producer(tmp_path):
    """Appending an event should publish it to the configured producer."""
    aggregate_id = str(uuid.uuid4())
    db_path = tmp_path / "events.db"

    producer = DummyProducer()
    store = EventStore(producer, db_path=db_path)

    event = _sample_event(aggregate_id)
    await store.append("crm.accounts", event)

    assert producer.published == [("crm.accounts", event, aggregate_id)]

    await store.close()
