"""
Materialize Event Reader

Durable event store reader that reconstructs aggregates from Kafka via Materialize.
"""

import asyncio
import json
from typing import Any, Dict

import psycopg

from shared.logging_config import get_logger

logger = get_logger(__name__)


class MaterializeEventReader:
    """
    Durable event reader using Materialize.

    Reads events from Kafka via Materialize views for aggregate reconstruction.
    This replaces the in-memory event log with a durable, queryable event store.
    """

    def __init__(self, connection_string: str):
        """Initialize with Materialize connection string.

        Args:
            connection_string: PostgreSQL connection string for Materialize
        """
        self._dsn = connection_string

    async def load_events(self, aggregate_id: str) -> list[Dict[str, Any]]:
        """Load all events for an aggregate from Materialize.

        Args:
            aggregate_id: The ID of the aggregate to load events for

        Returns:
            List of events in chronological order (by version)

        Raises:
            Exception: If database query fails
        """
        logger.info(
            "loading_events_from_materialize",
            aggregate_id=aggregate_id,
        )

        try:
            # Run sync psycopg in thread pool to avoid blocking
            events = await asyncio.to_thread(
                self._query_events,
                aggregate_id,
            )

            logger.info(
                "events_loaded",
                aggregate_id=aggregate_id,
                event_count=len(events),
            )

            return events

        except Exception as e:
            logger.error(
                "failed_to_load_events",
                aggregate_id=aggregate_id,
                error=str(e),
            )
            raise

    def _query_events(self, aggregate_id: str) -> list[Dict[str, Any]]:
        """Synchronous query execution (run in thread pool).

        Args:
            aggregate_id: The aggregate ID

        Returns:
            List of events ordered by version
        """
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                # Query events for this aggregate ordered by version
                # The full_event column contains the complete event envelope
                query = """
                    SELECT full_event
                    FROM v_aggregate_events
                    WHERE aggregate_id = %s
                    ORDER BY version ASC
                """

                cur.execute(query, (aggregate_id,))
                rows = cur.fetchall()

                # Parse JSON events
                events = []
                for row in rows:
                    # row[0] is already a dict from psycopg's JSONB parsing
                    event = row[0] if isinstance(row[0], dict) else json.loads(row[0])
                    events.append(event)

                return events

    async def get_aggregate_version(self, aggregate_id: str) -> int | None:
        """Get the current version of an aggregate (optimization).

        Uses the materialized snapshot view for fast lookups.

        Args:
            aggregate_id: The aggregate ID

        Returns:
            The latest version number, or None if aggregate doesn't exist
        """
        logger.debug(
            "getting_aggregate_version",
            aggregate_id=aggregate_id,
        )

        try:
            version = await asyncio.to_thread(
                self._query_version,
                aggregate_id,
            )

            logger.debug(
                "aggregate_version_retrieved",
                aggregate_id=aggregate_id,
                version=version,
            )

            return version

        except Exception as e:
            logger.error(
                "failed_to_get_version",
                aggregate_id=aggregate_id,
                error=str(e),
            )
            raise

    def _query_version(self, aggregate_id: str) -> int | None:
        """Synchronous version query (run in thread pool).

        Args:
            aggregate_id: The aggregate ID

        Returns:
            Latest version or None
        """
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                # Query the materialized snapshot view for fast lookup
                query = """
                    SELECT latest_version
                    FROM mv_aggregate_snapshots
                    WHERE aggregate_id = %s
                """

                cur.execute(query, (aggregate_id,))
                row = cur.fetchone()

                return row[0] if row else None

    async def aggregate_exists(self, aggregate_id: str) -> bool:
        """Check if an aggregate exists (has any events).

        Args:
            aggregate_id: The aggregate ID

        Returns:
            True if aggregate exists, False otherwise
        """
        version = await self.get_aggregate_version(aggregate_id)
        return version is not None
