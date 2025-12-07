"""Kafka consumer adapter - implements EventConsumer port."""
import logging
from datetime import datetime
from typing import Iterator, Any

import orjson
from kafka import KafkaConsumer as KafkaClient
from kafka.errors import KafkaError

from embedder.domain.models import ItemEvent
from embedder.ports.event_consumer import EventConsumer, EventConsumerError

logger = logging.getLogger(__name__)


class KafkaEventConsumer(EventConsumer):
    """
    Kafka implementation of EventConsumer port.

    This adapter translates between Kafka's API and our domain interface.
    Following Adapter pattern and Dependency Inversion Principle.
    """

    def __init__(
        self,
        brokers: str,
        topic: str,
        group_id: str = "embedder-worker",
        auto_commit: bool = False,
    ) -> None:
        """
        Initialize Kafka consumer.

        Args:
            brokers: Kafka broker addresses (comma-separated)
            topic: Topic to consume from
            group_id: Consumer group ID
            auto_commit: Whether to auto-commit offsets
        """
        self._brokers = brokers
        self._topic = topic
        self._group_id = group_id

        try:
            self._consumer = KafkaClient(
                topic,
                bootstrap_servers=brokers.split(","),
                group_id=group_id,
                enable_auto_commit=auto_commit,
                value_deserializer=self._deserialize_event,
                auto_offset_reset="earliest",
            )
            logger.info(
                f"Kafka consumer initialized: brokers={brokers}, topic={topic}, group={group_id}"
            )
        except KafkaError as e:
            raise EventConsumerError(f"Failed to initialize Kafka consumer: {e}") from e

    def _deserialize_event(self, raw_value: bytes) -> dict[str, Any]:
        """
        Deserialize event from JSON bytes.

        Args:
            raw_value: Raw bytes from Kafka

        Returns:
            Deserialized event dictionary
        """
        try:
            return orjson.loads(raw_value)
        except orjson.JSONDecodeError as e:
            logger.error(f"Failed to deserialize event: {e}")
            raise

    def _parse_event(self, event_data: dict[str, Any]) -> ItemEvent:
        """
        Parse event dictionary into domain model.

        Args:
            event_data: Raw event data

        Returns:
            Parsed ItemEvent

        Raises:
            ValueError: On invalid event data
        """
        return ItemEvent(
            event_type=event_data["event_type"],
            id=event_data["id"],
            path=event_data["path"],
            kind=event_data["kind"],
            version=int(event_data.get("version", 1)),
            ts=datetime.fromisoformat(event_data["ts"].replace("Z", "+00:00")),
            parent_id=event_data.get("parent_id"),
            metadata=event_data.get("metadata") or {},
            data=event_data.get("data") or {},
        )

    def consume(self) -> Iterator[ItemEvent]:
        """
        Consume events from Kafka and yield domain models.

        Yields:
            ItemEvent instances

        Raises:
            EventConsumerError: On unrecoverable Kafka errors
        """
        try:
            for message in self._consumer:
                try:
                    event = self._parse_event(message.value)
                    yield event
                except (KeyError, ValueError, TypeError) as e:
                    logger.warning(
                        f"Skipping invalid event at offset {message.offset}: {e}",
                        extra={"raw_event": message.value},
                    )
                    continue
        except KafkaError as e:
            raise EventConsumerError(f"Kafka consumption error: {e}") from e

    def commit(self) -> None:
        """
        Commit consumer offset.

        Raises:
            EventConsumerError: On commit failure
        """
        try:
            self._consumer.commit()
            logger.debug("Committed Kafka offset")
        except KafkaError as e:
            raise EventConsumerError(f"Failed to commit offset: {e}") from e

    def close(self) -> None:
        """Close Kafka consumer connection."""
        try:
            self._consumer.close()
            logger.info("Kafka consumer closed")
        except Exception as e:
            logger.warning(f"Error closing Kafka consumer: {e}")
