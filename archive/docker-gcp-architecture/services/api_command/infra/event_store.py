"""Event Store implementation with durable persistence."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from pathlib import Path
from threading import Lock
from typing import Any, Dict

from libs.eventbus import EventProducer

from shared.logging_config import get_logger

logger = get_logger(__name__)


class EventStore:
    """Append-only event store with Kafka publishing and SQLite durability."""

    def __init__(
        self,
        producer: EventProducer,
        *,
        db_path: str | os.PathLike[str] | None = None,
    ) -> None:
        self.producer = producer
        self._event_log: Dict[str, list[Dict[str, Any]]] = {}

        configured_path = Path(db_path) if db_path else Path(
            os.environ.get("EVENT_STORE_DB_PATH", "storage/event_store/events.db")
        )
        self._db_path = configured_path.resolve()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)

        self._lock = Lock()
        self._connection = sqlite3.connect(self._db_path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._initialize_schema()

        logger.info("event_store.initialized", db_path=str(self._db_path))

    @property
    def db_path(self) -> Path:
        """Return the path backing the durable event store."""
        return self._db_path

    def _initialize_schema(self) -> None:
        """Ensure the events table exists."""
        with self._lock:
            self._connection.execute("PRAGMA journal_mode=WAL;")
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    topic TEXT NOT NULL,
                    aggregate_id TEXT NOT NULL,
                    aggregate_type TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    occurred_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                """
            )
            self._connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_events_aggregate
                ON events (aggregate_id, version);
                """
            )
            self._connection.commit()

    async def append(self, topic: str, event: Dict[str, Any]) -> None:
        """Persist event to durable storage and publish to Kafka."""
        aggregate_id = str(event.get("aggregate", {}).get("id", ""))
        aggregate_type = event.get("aggregate", {}).get("type", "")
        event_type = event.get("type")
        event_id = event.get("event_id")

        if not aggregate_id:
            logger.warning(
                "event_store.missing_aggregate_id",
                topic=topic,
                event_id=event_id,
                event_type=event_type,
            )

        logger.info(
            "event_store.appending_event",
            topic=topic,
            event_type=event_type,
            event_id=event_id,
            aggregate_id=aggregate_id,
        )

        await asyncio.to_thread(
            self._persist_event,
            topic,
            aggregate_id,
            aggregate_type,
            event,
        )

        # Publish to Kafka without blocking the event loop
        await asyncio.to_thread(
            self.producer.publish,
            topic,
            event,
            aggregate_id or None,
        )

        if aggregate_id:
            stored_event = dict(event)
            self._event_log.setdefault(aggregate_id, []).append(stored_event)

        logger.info(
            "event_store.event_appended",
            topic=topic,
            event_type=event_type,
            event_id=event_id,
        )

    def _persist_event(
        self,
        topic: str,
        aggregate_id: str,
        aggregate_type: str,
        event: Dict[str, Any],
    ) -> None:
        """Synchronously persist the event into SQLite."""
        payload = json.dumps(event)
        version = event.get("aggregate", {}).get("version", 0)
        occurred_at = event.get("occurred_at")

        with self._lock:
            try:
                self._connection.execute(
                    """
                    INSERT INTO events (
                        event_id,
                        topic,
                        aggregate_id,
                        aggregate_type,
                        version,
                        occurred_at,
                        payload
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        str(event.get("event_id")),
                        topic,
                        aggregate_id,
                        aggregate_type,
                        int(version),
                        occurred_at,
                        payload,
                    ),
                )
                self._connection.commit()
            except sqlite3.IntegrityError:
                logger.warning(
                    "event_store.duplicate_event",
                    event_id=event.get("event_id"),
                )

    async def load_events(self, aggregate_id: str) -> list[Dict[str, Any]]:
        """Load all events for an aggregate from durable storage."""
        events = await asyncio.to_thread(self._load_events_sync, aggregate_id)
        if events:
            self._event_log[aggregate_id] = [dict(evt) for evt in events]
        return events

    def _load_events_sync(self, aggregate_id: str) -> list[Dict[str, Any]]:
        with self._lock:
            cursor = self._connection.execute(
                """
                SELECT payload
                FROM events
                WHERE aggregate_id = ?
                ORDER BY version ASC, id ASC;
                """,
                (aggregate_id,),
            )
            rows = cursor.fetchall()

        return [json.loads(row["payload"]) for row in rows]

    async def close(self) -> None:
        """Close the event store connection."""
        await asyncio.to_thread(self._close_sync)

    def _close_sync(self) -> None:
        with self._lock:
            connection = getattr(self, "_connection", None)
            if connection is not None:
                connection.close()
                self._connection = None  # type: ignore[assignment]
                logger.info("event_store.closed", db_path=str(self._db_path))
