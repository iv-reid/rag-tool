"""Base classes for aggregates in the domain layer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Type, TypeVar
import re
import uuid

from .exceptions import AggregateNotFound, ConcurrencyError


def _to_snake_case(name: str) -> str:
    s1 = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub("([a-z0-9])([A-Z])", r"\1_\2", s1).lower()


class AggregateRoot:
    """Base aggregate root providing event sourcing support."""

    aggregate_type: str = "Aggregate"

    def __init__(self, aggregate_id: str, version: int = 0) -> None:
        self.id = aggregate_id
        self._version = version
        self._uncommitted_events: List[Dict[str, Any]] = []

    @property
    def version(self) -> int:
        return self._version

    @property
    def uncommitted_events(self) -> List[Dict[str, Any]]:
        return list(self._uncommitted_events)

    def mark_events_committed(self) -> None:
        self._uncommitted_events.clear()

    def _raise_event(
        self,
        *,
        event_type: str,
        data: Dict[str, Any],
        meta: Dict[str, Any],
        actor: Dict[str, Any],
        topic: str,
        aggregate_type: str | None = None,
        aggregate_id: str | None = None,
        occured_at: datetime | None = None,
    ) -> Dict[str, Any]:
        occurred_at = occured_at or datetime.now(timezone.utc)
        agg_type = aggregate_type or self.aggregate_type
        agg_id = aggregate_id or self.id
        event = {
            "event_id": f"evt_{uuid.uuid4().hex}",
            "type": event_type,
            "occurred_at": occurred_at.isoformat(),
            "aggregate": {
                "type": agg_type,
                "id": agg_id,
                "version": self._version + 1,
            },
            "actor": actor,
            "data": data,
            "meta": meta,
            "topic": topic,
        }

        self._apply(event)
        self._uncommitted_events.append(event)
        self._version += 1
        return event

    def _apply(self, event: Dict[str, Any]) -> None:
        handler_name = f"_apply_{_to_snake_case(event['type'])}"
        handler = getattr(self, handler_name, None)
        if handler:
            handler(event)

    def _generate_correlation(self) -> str:
        return f"corr_{uuid.uuid4().hex}"

    @classmethod
    def from_history(
        cls: Type["AggregateRoot"], aggregate_id: str, events: List[Dict[str, Any]]
    ) -> "AggregateRoot":
        if not events:
            raise AggregateNotFound(f"No events found for aggregate {aggregate_id}")

        aggregate = cls(aggregate_id)
        for event in events:
            aggregate._apply(event)
            aggregate._version = event.get("aggregate", {}).get("version", aggregate.version)
        aggregate.mark_events_committed()
        return aggregate


T = TypeVar("T", bound=AggregateRoot)


class EventSourcedRepository:
    """Generic event-sourced repository base class."""

    def __init__(self, event_store: Any, aggregate_class: Type[T]) -> None:
        self._event_store = event_store
        self._aggregate_class = aggregate_class

    async def get(self, aggregate_id: str) -> T:
        events = await self._event_store.load_events(aggregate_id)
        if not events:
            raise AggregateNotFound(f"Aggregate {aggregate_id} not found")
        return self._aggregate_class.from_history(aggregate_id, events)

    async def get_optional(self, aggregate_id: str) -> T | None:
        events = await self._event_store.load_events(aggregate_id)
        if not events:
            return None
        return self._aggregate_class.from_history(aggregate_id, events)

    async def save(self, aggregate: T) -> None:
        uncommitted = aggregate.uncommitted_events
        if not uncommitted:
            return

        for event in uncommitted:
            topic = event.get("topic")
            event_payload = dict(event)
            event_payload.pop("topic", None)
            await self._event_store.append(topic, event_payload)
        aggregate.mark_events_committed()

    async def save_with_concurrency(self, aggregate: T, expected_version: int) -> None:
        current_events = await self._event_store.load_events(aggregate.id)
        current_version = current_events[-1]["aggregate"]["version"] if current_events else 0
        if current_version != expected_version:
            raise ConcurrencyError(
                f"Version mismatch for aggregate {aggregate.id}: "
                f"expected {expected_version}, got {current_version}"
            )
        await self.save(aggregate)


__all__ = ["AggregateRoot", "EventSourcedRepository", "AggregateNotFound", "ConcurrencyError"]
