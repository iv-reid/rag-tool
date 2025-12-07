"""Shared test fixtures for domain aggregate tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest

from services.api_command.infra.event_store import EventStore


class DummyProducer:
    """Lightweight stand-in for the Kafka producer."""

    def __init__(self) -> None:
        self.published: list[tuple[str, dict[str, Any], str | None]] = []

    def publish(self, topic: str, event: dict[str, Any], partition_key: str | None = None) -> None:
        self.published.append((topic, event, partition_key))


@pytest.fixture
async def event_store(tmp_path: Path) -> AsyncIterator[EventStore]:
    """Provide an isolated event store backed by a temporary SQLite database."""

    db_path = tmp_path / "events.db"
    store = EventStore(DummyProducer(), db_path=db_path)
    try:
        yield store
    finally:
        await store.close()


@pytest.fixture
def actor_factory() -> Callable[[str], dict[str, Any]]:
    """Return a factory for constructing actor payloads with sensible defaults."""

    def _factory(role: str, *, account_id: str = "acct", client_id: str = "client") -> dict[str, Any]:
        return {
            "user_id": f"user-{role}",
            "role": role,
            "account_id": account_id,
            "client_id": client_id,
        }

    return _factory
