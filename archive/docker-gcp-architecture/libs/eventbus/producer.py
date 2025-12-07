"""
Event Producer

Wraps Kafka producer with Agency OS conventions:
- Automatic partitioning by aggregate ID
- Event envelope serialization
- Correlation ID propagation
- OpenTelemetry tracing
"""

import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

from kafka import KafkaProducer
from kafka.errors import KafkaError
from opentelemetry import trace

from shared.exceptions import KafkaConnectionError, EventPublishError
from shared.logging_config import get_logger

logger = get_logger(__name__)
tracer = trace.get_tracer(__name__)


@dataclass
class ProducerConfig:
    """Kafka producer configuration"""

    bootstrap_servers: str = "localhost:19092"
    client_id: str = "agency-os-producer"
    acks: str = "all"  # Wait for all replicas
    retries: int = 3
    max_in_flight_requests: int = 5
    compression_type: str = "snappy"
    batch_size: int = 16384
    linger_ms: int = 10


class EventProducer:
    """
    Kafka event producer with Agency OS conventions.

    Example:
        producer = EventProducer(config)
        await producer.publish(
            topic="crm.accounts",
            event=account_created_event,
            partition_key=account_id
        )
    """

    def __init__(self, config: ProducerConfig) -> None:
        self.config = config
        self.producer: Optional[KafkaProducer] = None
        self._connect()

    def _connect(self) -> None:
        """Establish connection to Kafka"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.config.bootstrap_servers.split(","),
                client_id=self.config.client_id,
                acks=self.config.acks,
                retries=self.config.retries,
                max_in_flight_requests_per_connection=self.config.max_in_flight_requests,
                compression_type=self.config.compression_type,
                batch_size=self.config.batch_size,
                linger_ms=self.config.linger_ms,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
            )
            logger.info(
                "kafka_producer_connected",
                bootstrap_servers=self.config.bootstrap_servers,
            )
        except KafkaError as e:
            logger.error(
                "kafka_producer_connection_failed",
                error=str(e),
                bootstrap_servers=self.config.bootstrap_servers,
            )
            raise KafkaConnectionError(
                "Failed to connect to Kafka",
                details={"bootstrap_servers": self.config.bootstrap_servers, "error": str(e)},
            )

    def publish(
        self,
        topic: str,
        event: Dict[str, Any],
        partition_key: Optional[str] = None,
    ) -> None:
        """
        Publish event to Kafka topic.

        Args:
            topic: Target topic (e.g., "crm.accounts")
            event: Event payload (must include event_id, type, occurred_at, aggregate, data)
            partition_key: Key for partitioning (defaults to aggregate.id)

        Raises:
            EventPublishError: If publish fails
        """
        if not self.producer:
            raise KafkaConnectionError("Producer not connected")

        # Extract partition key from aggregate ID if not provided
        if partition_key is None:
            partition_key = event.get("aggregate", {}).get("id")

        if not partition_key:
            raise ValueError("partition_key or aggregate.id required for publishing")

        # Start tracing span
        with tracer.start_as_current_span("publish_event") as span:
            span.set_attribute("messaging.system", "kafka")
            span.set_attribute("messaging.destination", topic)
            span.set_attribute("messaging.destination_kind", "topic")
            span.set_attribute("event.type", event.get("type"))
            span.set_attribute("event.id", event.get("event_id"))
            span.set_attribute("aggregate.id", partition_key)

            try:
                future = self.producer.send(
                    topic=topic,
                    value=event,
                    key=partition_key,
                )

                # Wait for confirmation (synchronous for reliability)
                record_metadata = future.get(timeout=10)

                logger.info(
                    "event_published",
                    topic=topic,
                    partition=record_metadata.partition,
                    offset=record_metadata.offset,
                    event_type=event.get("type"),
                    event_id=event.get("event_id"),
                    aggregate_id=partition_key,
                )

                span.set_attribute("messaging.kafka.partition", record_metadata.partition)
                span.set_attribute("messaging.kafka.offset", record_metadata.offset)

            except KafkaError as e:
                logger.error(
                    "event_publish_failed",
                    topic=topic,
                    event_type=event.get("type"),
                    event_id=event.get("event_id"),
                    error=str(e),
                )
                span.set_attribute("error", True)
                span.set_attribute("error.message", str(e))

                raise EventPublishError(
                    "Failed to publish event",
                    details={
                        "topic": topic,
                        "event_type": event.get("type"),
                        "event_id": event.get("event_id"),
                        "error": str(e),
                    },
                )

    def flush(self) -> None:
        """Flush any pending messages"""
        if self.producer:
            self.producer.flush()
            logger.debug("kafka_producer_flushed")

    def close(self) -> None:
        """Close producer connection"""
        if self.producer:
            self.producer.close()
            logger.info("kafka_producer_closed")
            self.producer = None
