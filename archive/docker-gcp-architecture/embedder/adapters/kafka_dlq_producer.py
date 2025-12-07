"""Kafka DLQ producer adapter - implements DLQProducer port."""
import logging
from typing import Any
from datetime import datetime

import orjson
from kafka import KafkaProducer
from kafka.errors import KafkaError

from embedder.ports.dlq_producer import DLQProducer, DLQProducerError

logger = logging.getLogger(__name__)


class KafkaDLQProducer(DLQProducer):
    """
    Kafka implementation of DLQProducer port.

    This adapter publishes failed events to a dead-letter queue topic.
    Following Adapter pattern and Dependency Inversion Principle.
    """

    def __init__(self, brokers: str, dlq_topic: str = "items-dlq") -> None:
        """
        Initialize Kafka DLQ producer.

        Args:
            brokers: Kafka broker addresses (comma-separated)
            dlq_topic: Dead-letter queue topic name

        Raises:
            DLQProducerError: On initialization failure
        """
        self._brokers = brokers
        self._dlq_topic = dlq_topic

        try:
            self._producer = KafkaProducer(
                bootstrap_servers=brokers.split(","),
                value_serializer=lambda v: orjson.dumps(v),
            )
            logger.info(f"Kafka DLQ producer initialized: topic={dlq_topic}")
        except KafkaError as e:
            raise DLQProducerError(f"Failed to initialize DLQ producer: {e}") from e

    def send(self, event: dict[str, Any], error: str, retry_count: int) -> None:
        """
        Send failed event to DLQ with error context.

        Args:
            event: Original event data
            error: Error message/reason
            retry_count: Number of retry attempts made

        Raises:
            DLQProducerError: On send failure
        """
        dlq_event = {
            "original_event": event,
            "error": error,
            "retry_count": retry_count,
            "failed_at": datetime.utcnow().isoformat(),
        }

        try:
            future = self._producer.send(self._dlq_topic, value=dlq_event)
            # Block until sent or timeout
            future.get(timeout=10)
            logger.warning(
                f"Event sent to DLQ: item_id={event.get('id')}, error={error}, retries={retry_count}"
            )
        except KafkaError as e:
            raise DLQProducerError(f"Failed to send event to DLQ: {e}") from e

    def close(self) -> None:
        """Close Kafka DLQ producer connection."""
        try:
            self._producer.flush()
            self._producer.close()
            logger.info("Kafka DLQ producer closed")
        except Exception as e:
            logger.warning(f"Error closing DLQ producer: {e}")
