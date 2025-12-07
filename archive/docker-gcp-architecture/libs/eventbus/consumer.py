"""
Event Consumer

Wraps Kafka consumer with Agency OS conventions:
- Event deserialization and validation
- Automatic offset management
- Correlation ID propagation
- OpenTelemetry tracing
- Graceful shutdown handling
"""

import json
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from kafka import KafkaConsumer
from kafka.errors import KafkaError
from opentelemetry import trace

from shared.exceptions import (
    ConsumerError,
    KafkaConnectionError,
    MessageSerializationError,
    OffsetCommitError,
)
from shared.logging_config import get_logger, set_correlation_id, clear_correlation_id

logger = get_logger(__name__)
tracer = trace.get_tracer(__name__)


@dataclass
class ConsumerConfig:
    """Kafka consumer configuration"""

    bootstrap_servers: str = "localhost:19092"
    group_id: str = "agency-os-consumer-group"
    topics: List[str] = None
    auto_offset_reset: str = "earliest"  # earliest, latest, or none
    enable_auto_commit: bool = False  # Manual commit for reliability
    max_poll_records: int = 500
    max_poll_interval_ms: int = 300000  # 5 minutes
    session_timeout_ms: int = 10000
    heartbeat_interval_ms: int = 3000
    fetch_min_bytes: int = 1
    fetch_max_wait_ms: int = 500
    client_id: str = "agency-os-consumer"

    def __post_init__(self) -> None:
        """Validate configuration"""
        if self.topics is None:
            self.topics = []
        if not self.topics:
            raise ValueError("At least one topic must be specified")


class EventConsumer:
    """
    Kafka event consumer with Agency OS conventions.

    Example:
        config = ConsumerConfig(
            bootstrap_servers="localhost:19092",
            group_id="my-service",
            topics=["crm.accounts", "crm.contacts"]
        )
        consumer = EventConsumer(config)

        try:
            for event in consumer.poll():
                # Process event
                print(f"Received: {event}")
                consumer.commit()
        finally:
            consumer.close()
    """

    def __init__(self, config: ConsumerConfig) -> None:
        """Initialize the event consumer.

        Args:
            config: Consumer configuration

        Raises:
            KafkaConnectionError: If connection to Kafka fails
        """
        self.config = config
        self.consumer: Optional[KafkaConsumer] = None
        self._running = False
        self._connect()

    def _connect(self) -> None:
        """Establish connection to Kafka"""
        try:
            self.consumer = KafkaConsumer(
                *self.config.topics,
                bootstrap_servers=self.config.bootstrap_servers.split(","),
                group_id=self.config.group_id,
                client_id=self.config.client_id,
                auto_offset_reset=self.config.auto_offset_reset,
                enable_auto_commit=self.config.enable_auto_commit,
                max_poll_records=self.config.max_poll_records,
                max_poll_interval_ms=self.config.max_poll_interval_ms,
                session_timeout_ms=self.config.session_timeout_ms,
                heartbeat_interval_ms=self.config.heartbeat_interval_ms,
                fetch_min_bytes=self.config.fetch_min_bytes,
                fetch_max_wait_ms=self.config.fetch_max_wait_ms,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")) if v else None,
                key_deserializer=lambda k: k.decode("utf-8") if k else None,
            )
            self._running = True
            logger.info(
                "kafka_consumer_connected",
                bootstrap_servers=self.config.bootstrap_servers,
                group_id=self.config.group_id,
                topics=self.config.topics,
            )
        except KafkaError as e:
            logger.error(
                "kafka_consumer_connection_failed",
                error=str(e),
                bootstrap_servers=self.config.bootstrap_servers,
                group_id=self.config.group_id,
            )
            raise KafkaConnectionError(
                "Failed to connect to Kafka",
                details={
                    "bootstrap_servers": self.config.bootstrap_servers,
                    "group_id": self.config.group_id,
                    "error": str(e),
                },
            )

    def subscribe(self, topics: List[str]) -> None:
        """Subscribe to additional topics.

        Args:
            topics: List of topic names to subscribe to

        Raises:
            ConsumerError: If subscription fails
        """
        if not self.consumer:
            raise KafkaConnectionError("Consumer not connected")

        try:
            self.consumer.subscribe(topics)
            self.config.topics.extend(topics)
            logger.info("kafka_consumer_subscribed", topics=topics)
        except KafkaError as e:
            logger.error("kafka_consumer_subscribe_failed", topics=topics, error=str(e))
            raise ConsumerError(
                "Failed to subscribe to topics",
                details={"topics": topics, "error": str(e)},
            )

    def poll(
        self, timeout_ms: int = 1000, max_records: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Poll for new events.

        Args:
            timeout_ms: Maximum time to block waiting for messages
            max_records: Maximum number of records to return (None = use config value)

        Returns:
            List of deserialized events with metadata

        Raises:
            ConsumerError: If polling fails
        """
        if not self.consumer:
            raise KafkaConnectionError("Consumer not connected")

        if not self._running:
            return []

        try:
            # Poll for messages
            records = self.consumer.poll(
                timeout_ms=timeout_ms,
                max_records=max_records or self.config.max_poll_records,
            )

            events = []
            for topic_partition, messages in records.items():
                for message in messages:
                    event = self._deserialize_event(message, topic_partition)
                    if event:
                        events.append(event)

            if events:
                logger.debug("events_polled", count=len(events))

            return events

        except MessageSerializationError:
            # Re-raise deserialization errors
            raise
        except KafkaError as e:
            logger.error("kafka_consumer_poll_failed", error=str(e))
            raise ConsumerError(
                "Failed to poll for events", details={"error": str(e)}
            )

    def _deserialize_event(
        self, message: Any, topic_partition: Any
    ) -> Optional[Dict[str, Any]]:
        """Deserialize Kafka message into event with metadata.

        Args:
            message: Kafka message
            topic_partition: TopicPartition object

        Returns:
            Event dictionary with metadata

        Raises:
            MessageSerializationError: If deserialization fails
        """
        try:
            event = message.value
            if not isinstance(event, dict):
                raise MessageSerializationError(
                    "Event value must be a dictionary",
                    details={"value_type": type(event).__name__},
                )

            # Extract correlation ID from event and set in context
            correlation_id = event.get("correlation_id")
            if correlation_id:
                set_correlation_id(correlation_id)

            # Add Kafka metadata to event
            enriched_event = {
                **event,
                "_metadata": {
                    "topic": topic_partition.topic,
                    "partition": topic_partition.partition,
                    "offset": message.offset,
                    "timestamp": message.timestamp,
                    "key": message.key,
                },
            }

            # Start tracing span for event processing
            with tracer.start_as_current_span("consume_event") as span:
                span.set_attribute("messaging.system", "kafka")
                span.set_attribute("messaging.source", topic_partition.topic)
                span.set_attribute("messaging.destination_kind", "topic")
                span.set_attribute("messaging.kafka.partition", topic_partition.partition)
                span.set_attribute("messaging.kafka.offset", message.offset)
                span.set_attribute("event.type", event.get("type", "unknown"))
                span.set_attribute("event.id", event.get("event_id", "unknown"))

                logger.debug(
                    "event_consumed",
                    topic=topic_partition.topic,
                    partition=topic_partition.partition,
                    offset=message.offset,
                    event_type=event.get("type"),
                    event_id=event.get("event_id"),
                )

            return enriched_event

        except (json.JSONDecodeError, TypeError, ValueError) as e:
            logger.error(
                "event_deserialization_failed",
                topic=topic_partition.topic,
                partition=topic_partition.partition,
                offset=message.offset,
                error=str(e),
            )
            raise MessageSerializationError(
                "Failed to deserialize event",
                details={
                    "topic": topic_partition.topic,
                    "partition": topic_partition.partition,
                    "offset": message.offset,
                    "error": str(e),
                },
            )
        finally:
            # Clear correlation ID from context
            clear_correlation_id()

    def commit(self, offsets: Optional[Dict[Any, Any]] = None) -> None:
        """Commit offsets to Kafka.

        Args:
            offsets: Optional specific offsets to commit (None = commit all processed)

        Raises:
            OffsetCommitError: If commit fails
        """
        if not self.consumer:
            raise KafkaConnectionError("Consumer not connected")

        try:
            if offsets:
                self.consumer.commit(offsets=offsets)
                logger.debug("kafka_offsets_committed", offsets=offsets)
            else:
                self.consumer.commit()
                logger.debug("kafka_offsets_committed", mode="auto")
        except KafkaError as e:
            logger.error("kafka_offset_commit_failed", error=str(e))
            raise OffsetCommitError(
                "Failed to commit offsets", details={"error": str(e)}
            )

    def seek_to_beginning(self) -> None:
        """Seek to the beginning of all assigned partitions."""
        if not self.consumer:
            raise KafkaConnectionError("Consumer not connected")

        try:
            self.consumer.seek_to_beginning()
            logger.info("kafka_consumer_seek_to_beginning")
        except KafkaError as e:
            logger.error("kafka_consumer_seek_failed", error=str(e))
            raise ConsumerError(
                "Failed to seek to beginning", details={"error": str(e)}
            )

    def seek_to_end(self) -> None:
        """Seek to the end of all assigned partitions."""
        if not self.consumer:
            raise KafkaConnectionError("Consumer not connected")

        try:
            self.consumer.seek_to_end()
            logger.info("kafka_consumer_seek_to_end")
        except KafkaError as e:
            logger.error("kafka_consumer_seek_failed", error=str(e))
            raise ConsumerError("Failed to seek to end", details={"error": str(e)})

    def pause(self) -> None:
        """Pause consumption from all assigned partitions."""
        if not self.consumer:
            raise KafkaConnectionError("Consumer not connected")

        try:
            partitions = self.consumer.assignment()
            if partitions:
                self.consumer.pause(*partitions)
                logger.info("kafka_consumer_paused", partitions=len(partitions))
        except KafkaError as e:
            logger.error("kafka_consumer_pause_failed", error=str(e))
            raise ConsumerError("Failed to pause consumer", details={"error": str(e)})

    def resume(self) -> None:
        """Resume consumption from all assigned partitions."""
        if not self.consumer:
            raise KafkaConnectionError("Consumer not connected")

        try:
            partitions = self.consumer.assignment()
            if partitions:
                self.consumer.resume(*partitions)
                logger.info("kafka_consumer_resumed", partitions=len(partitions))
        except KafkaError as e:
            logger.error("kafka_consumer_resume_failed", error=str(e))
            raise ConsumerError("Failed to resume consumer", details={"error": str(e)})

    def process_events(
        self, handler: Callable[[Dict[str, Any]], None], auto_commit: bool = True
    ) -> None:
        """Process events continuously with a handler function.

        Args:
            handler: Function to process each event
            auto_commit: Whether to automatically commit after successful processing

        Example:
            def handle_event(event):
                print(f"Processing: {event['type']}")

            consumer.process_events(handle_event)
        """
        logger.info("kafka_consumer_processing_started")

        try:
            while self._running:
                events = self.poll()

                for event in events:
                    try:
                        with tracer.start_as_current_span("process_event") as span:
                            span.set_attribute("event.type", event.get("type"))
                            span.set_attribute("event.id", event.get("event_id"))

                            # Set correlation ID for logging
                            correlation_id = event.get("correlation_id")
                            if correlation_id:
                                set_correlation_id(correlation_id)

                            # Process the event
                            handler(event)

                            logger.info(
                                "event_processed",
                                event_type=event.get("type"),
                                event_id=event.get("event_id"),
                            )

                            # Clear correlation ID
                            clear_correlation_id()

                    except Exception as e:
                        logger.error(
                            "event_processing_failed",
                            event_type=event.get("type"),
                            event_id=event.get("event_id"),
                            error=str(e),
                        )
                        # Clear correlation ID on error
                        clear_correlation_id()
                        raise

                if auto_commit and events:
                    self.commit()

        except KeyboardInterrupt:
            logger.info("kafka_consumer_interrupted")
            self.stop()

    def stop(self) -> None:
        """Stop the consumer gracefully."""
        self._running = False
        logger.info("kafka_consumer_stopped")

    def close(self) -> None:
        """Close consumer connection and clean up resources."""
        self.stop()
        if self.consumer:
            try:
                self.consumer.close()
                logger.info("kafka_consumer_closed")
            except KafkaError as e:
                logger.error("kafka_consumer_close_failed", error=str(e))
            finally:
                self.consumer = None
