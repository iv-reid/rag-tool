"""
Saga Worker Main Entry Point.

Initializes and runs the saga worker service that consumes domain events
and orchestrates long-running business workflows (sagas).
"""

import asyncio
import os
import signal
import sys
from typing import Optional

import psycopg
import structlog

from libs.eventbus.consumer import KafkaEventConsumer
from libs.eventbus.producer import KafkaEventProducer
from libs.saga import SagaRepository
from services.api_command.infra.event_store import EventStore
from services.sagas.worker import SagaWorker

logger = structlog.get_logger(__name__)


class MaterializeSagaRepository(SagaRepository):
    """Saga repository implementation using synchronous psycopg for Materialize."""

    def __init__(self, connection_string: str):
        """Initialize with Materialize connection string."""
        self.dsn = connection_string
        self._conn: Optional[psycopg.Connection] = None

    def _get_connection(self) -> psycopg.Connection:
        """Get or create database connection."""
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(self.dsn)
        return self._conn

    async def save(self, saga) -> None:
        """Save saga state (async wrapper for sync operation)."""
        await asyncio.to_thread(self._save_sync, saga)

    def _save_sync(self, saga) -> None:
        """Synchronous save operation."""
        saga_data = saga.to_dict()

        query = """
            INSERT INTO saga_state (
                saga_id,
                saga_type,
                state,
                context,
                completed_steps,
                current_step,
                error,
                started_at,
                completed_at,
                updated_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW()
            )
            ON CONFLICT (saga_id) DO UPDATE SET
                state = EXCLUDED.state,
                context = EXCLUDED.context,
                completed_steps = EXCLUDED.completed_steps,
                current_step = EXCLUDED.current_step,
                error = EXCLUDED.error,
                completed_at = EXCLUDED.completed_at,
                updated_at = NOW()
        """

        conn = self._get_connection()
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    saga_data["saga_id"],
                    saga_data["saga_type"],
                    saga_data["state"],
                    saga_data["context"],
                    saga_data["completed_steps"],
                    saga_data["current_step"],
                    saga_data["error"],
                    saga_data["started_at"],
                    saga_data["completed_at"],
                ),
            )
            conn.commit()

    async def get(self, saga_id: str, saga_class):
        """Get saga by ID (async wrapper)."""
        return await asyncio.to_thread(self._get_sync, saga_id, saga_class)

    def _get_sync(self, saga_id: str, saga_class):
        """Synchronous get operation."""
        query = """
            SELECT
                saga_id,
                saga_type,
                state,
                context,
                completed_steps,
                current_step,
                error,
                started_at,
                completed_at
            FROM saga_state
            WHERE saga_id = %s
        """

        conn = self._get_connection()
        with conn.cursor() as cur:
            cur.execute(query, (saga_id,))
            row = cur.fetchone()

            if not row:
                return None

            data = {
                "saga_id": row[0],
                "saga_type": row[1],
                "state": row[2],
                "context": row[3] or {},
                "completed_steps": row[4] or [],
                "current_step": row[5],
                "error": row[6],
                "started_at": row[7],
                "completed_at": row[8],
            }

            return saga_class.from_dict(data)

    async def get_by_state(self, state: str, limit: int = 100):
        """Get sagas by state (async wrapper)."""
        return await asyncio.to_thread(self._get_by_state_sync, state, limit)

    def _get_by_state_sync(self, state: str, limit: int):
        """Synchronous get by state operation."""
        query = """
            SELECT
                saga_id,
                saga_type,
                state,
                context,
                completed_steps,
                current_step,
                error,
                started_at,
                completed_at
            FROM saga_state
            WHERE state = %s
            ORDER BY started_at ASC
            LIMIT %s
        """

        conn = self._get_connection()
        with conn.cursor() as cur:
            cur.execute(query, (state, limit))
            rows = cur.fetchall()

            return [
                {
                    "saga_id": row[0],
                    "saga_type": row[1],
                    "state": row[2],
                    "context": row[3] or {},
                    "completed_steps": row[4] or [],
                    "current_step": row[5],
                    "error": row[6],
                    "started_at": row[7],
                    "completed_at": row[8],
                }
                for row in rows
            ]

    def close(self):
        """Close database connection."""
        if self._conn and not self._conn.closed:
            self._conn.close()


async def main():
    """Main entry point for saga worker service."""
    logger.info("saga_worker.initializing", version="2.0.0")

    # Get configuration from environment
    kafka_brokers = os.getenv("KAFKA_BROKERS", "redpanda:9092")
    materialize_dsn = os.getenv(
        "MATERIALIZE_DSN",
        "postgresql://materialize@materialize:6875/materialize",
    )
    consumer_group = os.getenv("SAGA_CONSUMER_GROUP", "saga-worker")

    # Initialize Kafka consumer
    kafka_consumer = KafkaEventConsumer(
        kafka_brokers=kafka_brokers,
        group_id=consumer_group,
    )
    logger.info("kafka_consumer.initialized", brokers=kafka_brokers, group=consumer_group)

    # Initialize Kafka producer (for event store)
    kafka_producer = KafkaEventProducer(kafka_brokers=kafka_brokers)
    logger.info("kafka_producer.initialized", brokers=kafka_brokers)

    # Initialize saga repository
    try:
        saga_repo = MaterializeSagaRepository(materialize_dsn)
        logger.info("saga_repository.initialized", dsn=materialize_dsn)
    except Exception as e:
        logger.error("saga_repository.init_failed", error=str(e), exc_info=True)
        sys.exit(1)

    # Initialize event store
    event_store = EventStore(kafka_producer)
    logger.info("event_store.initialized")

    # Initialize saga worker
    worker = SagaWorker(kafka_consumer, saga_repo, event_store)
    logger.info("saga_worker.initialized")

    # Setup graceful shutdown
    shutdown_event = asyncio.Event()

    def signal_handler(sig, frame):
        """Handle shutdown signals."""
        logger.info("saga_worker.shutdown_signal_received", signal=sig)
        shutdown_event.set()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Start worker
    try:
        logger.info("saga_worker.starting")
        # Run worker.start() but allow shutdown
        worker_task = asyncio.create_task(worker.start())
        shutdown_task = asyncio.create_task(shutdown_event.wait())

        # Wait for either worker to finish or shutdown signal
        done, pending = await asyncio.wait(
            {worker_task, shutdown_task},
            return_when=asyncio.FIRST_COMPLETED,
        )

        # Cancel pending tasks
        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        logger.info("saga_worker.stopping")
        await worker.stop()

        # Cleanup
        saga_repo.close()
        logger.info("saga_worker.stopped")

    except Exception as e:
        logger.error("saga_worker.error", error=str(e), exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
