"""
Google Cloud Pub/Sub Event Bus Adapter.

Replaces Kafka/Redpanda with Google Cloud Pub/Sub for event streaming.
Maintains compatibility with existing EventEnvelope schema.
"""
import json
import logging
import os
from typing import Callable, Optional
from concurrent.futures import TimeoutError as FuturesTimeoutError

from google.cloud import pubsub_v1
from google.cloud.pubsub_v1.subscriber.message import Message
from google.api_core import retry

from libs.schemas.events import EventEnvelope

logger = logging.getLogger(__name__)


class PubSubEventBus:
    """
    Pub/Sub implementation of event bus.

    Replaces Kafka producer/consumer with Pub/Sub publisher/subscriber.
    Maintains at-least-once delivery semantics.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        timeout: float = 10.0,
        max_messages: int = 100,
        max_bytes: int = 100 * 1024 * 1024,  # 100 MB
    ):
        """
        Initialize Pub/Sub event bus.

        Args:
            project_id: GCP project ID (defaults to env var GCP_PROJECT_ID)
            timeout: Publish timeout in seconds
            max_messages: Maximum messages per subscriber pull
            max_bytes: Maximum bytes per subscriber pull
        """
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        if not self.project_id:
            raise ValueError("GCP_PROJECT_ID must be set")

        self.timeout = timeout
        self.max_messages = max_messages
        self.max_bytes = max_bytes

        # Initialize clients
        publisher_options = pubsub_v1.types.PublisherOptions(enable_message_ordering=True)
        self.publisher = pubsub_v1.PublisherClient(publisher_options=publisher_options)
        self.subscriber = pubsub_v1.SubscriberClient()

        # Track active subscriptions
        self._subscriptions = {}

        # Verify topic exists (fail fast at startup)
        try:
            topic_path = self.publisher.topic_path(self.project_id, "domain-events")
            self.publisher.get_topic(request={"topic": topic_path})
            logger.info(f"Verified topic exists: domain-events")
        except Exception as e:
            logger.error(f"Topic 'domain-events' does not exist: {e}")
            raise ValueError(f"Pub/Sub topic 'domain-events' must be created before starting service")

        logger.info(
            "PubSubEventBus initialized",
            extra={
                "project_id": self.project_id,
                "timeout": timeout,
                "max_messages": max_messages,
            },
        )

    def _topic_path(self, topic: str) -> str:
        """Get full topic path."""
        return self.publisher.topic_path(self.project_id, topic)

    def _subscription_path(self, subscription: str) -> str:
        """Get full subscription path."""
        return self.subscriber.subscription_path(self.project_id, subscription)

    async def publish(
        self,
        topic: str,
        event: EventEnvelope,
        ordering_key: Optional[str] = None,
    ) -> str:
        """
        Publish event to Pub/Sub topic.

        Args:
            topic: Topic name (e.g., "domain-events")
            event: Event envelope to publish
            ordering_key: Optional ordering key for message ordering
                         (typically aggregate_id for event sourcing)

        Returns:
            Message ID from Pub/Sub

        Raises:
            Exception: If publish fails after retries

        Example:
            >>> from libs.schemas.events import EventEnvelope, EventAggregate
            >>> bus = PubSubEventBus()
            >>> event = EventEnvelope(
            ...     event_id="some-id", type="item.created", aggregate=EventAggregate(id="123", type="item")
            ... )
            >>> await bus.publish("domain-events", event)
        """
        topic_path = self._topic_path(topic)

        # Serialize event to JSON
        event_dict = event.model_dump(mode="json")
        message_data = json.dumps(event_dict, default=str).encode("utf-8")

        # Check size
        if len(message_data) > 10 * 1024 * 1024:  # 10MB
            logger.error(f"Event too large: {len(message_data)} bytes")
            raise ValueError(f"Event size {len(message_data)} exceeds Pub/Sub 10MB limit")

        # Add event metadata as Pub/Sub message attributes
        attributes = {
            "event_type": event.type,
            "aggregate_type": event.aggregate.type,
            "aggregate_id": event.aggregate.id,
            "account_id": event.meta.account_id or "",
            "privacy_level": event.meta.privacy_level.value if event.meta.privacy_level else "PUBLIC",
        }

        # Publish with retry
        try:
            future = self.publisher.publish(
                topic_path,
                message_data,
                ordering_key=ordering_key or event.aggregate.id,  # Use aggregate_id for ordering
                **attributes,
            )

            # Wait for publish confirmation
            message_id = future.result(timeout=self.timeout)

            logger.info(
                "Event published to Pub/Sub",
                extra={
                    "topic": topic,
                    "event_type": event.type,
                    "event_id": event.event_id,
                    "message_id": message_id,
                    "aggregate_id": event.aggregate.id,
                },
            )

            return message_id

        except FuturesTimeoutError:
            logger.error(
                "Publish timeout",
                extra={
                    "topic": topic,
                    "event_type": event.type,
                    "event_id": event.event_id,
                },
            )
            raise
        except Exception as e:
            logger.error(
                "Failed to publish event",
                extra={
                    "topic": topic,
                    "event_type": event.type,
                    "event_id": event.event_id,
                    "error": str(e),
                },
            )
            raise

    def subscribe(
        self,
        subscription: str,
        callback: Callable[[EventEnvelope], None],
        enable_exactly_once: bool = False,
    ) -> pubsub_v1.subscriber.futures.StreamingPullFuture:
        """
        Subscribe to Pub/Sub subscription.

        Args:
            subscription: Subscription name (e.g., "embedder-sub")
            callback: Callback function that accepts EventEnvelope
            enable_exactly_once: Enable exactly-once delivery (requires Pub/Sub Lite)

        Returns:
            StreamingPullFuture that can be cancelled

        Example:
            >>> def handle_event(event: EventEnvelope):
            ...     print(f"Received: {event.type}")
            >>>
            >>> bus = PubSubEventBus()
            >>> future = bus.subscribe("my-sub", handle_event)
            >>>
            >>> # Block until cancelled
            >>> try:
            ...     future.result()
            ... except KeyboardInterrupt:
            ...     future.cancel()
        """
        subscription_path = self._subscription_path(subscription)

        # Verify subscription exists
        try:
            self.subscriber.get_subscription(request={"subscription": subscription_path})
            logger.info(f"Verified subscription exists: {subscription}")
        except Exception as e:
            logger.error(f"Subscription '{subscription}' does not exist: {e}")
            raise ValueError(f"Pub/Sub subscription '{subscription}' must be created before starting service")

        def _message_callback(message: Message) -> None:
            """Internal callback that wraps user callback."""
            try:
                # Parse message data
                event_dict = json.loads(message.data.decode("utf-8"))
                event = EventEnvelope.model_validate(event_dict)

                logger.debug(
                    "Received event from Pub/Sub",
                    extra={
                        "subscription": subscription,
                        "event_type": event.type,
                        "event_id": event.event_id,
                        "message_id": message.message_id,
                    },
                )

                # Call user callback
                callback(event)

                # Acknowledge message
                message.ack()

                logger.debug(
                    "Event processed successfully",
                    extra={
                        "subscription": subscription,
                        "event_id": event.event_id,
                        "message_id": message.message_id,
                    },
                )

            except Exception as e:
                logger.error(
                    "Error processing event",
                    extra={
                        "subscription": subscription,
                        "message_id": message.message_id,
                        "error": str(e),
                    },
                    exc_info=True,
                )
                # Nack message to retry
                message.nack()

        # Configure flow control
        flow_control = pubsub_v1.types.FlowControl(
            max_messages=10,  # Reduce from 100
            max_bytes=10 * 1024 * 1024,  # 10MB instead of 100MB
        )

        # Start streaming pull
        streaming_pull_future = self.subscriber.subscribe(
            subscription_path,
            callback=_message_callback,
            flow_control=flow_control,
        )

        # Track subscription
        self._subscriptions[subscription] = streaming_pull_future

        logger.info(
            "Started Pub/Sub subscription",
            extra={
                "subscription": subscription,
                "max_messages": self.max_messages,
                "exactly_once": enable_exactly_once,
            },
        )

        return streaming_pull_future

    def pull_once(
        self,
        subscription: str,
        max_messages: int = 10,
    ) -> list[EventEnvelope]:
        """
        Pull messages synchronously (useful for testing/batch processing).

        Args:
            subscription: Subscription name
            max_messages: Maximum messages to pull

        Returns:
            List of EventEnvelope objects
        """
        subscription_path = self._subscription_path(subscription)

        response = self.subscriber.pull(
            request={
                "subscription": subscription_path,
                "max_messages": max_messages,
            },
            retry=retry.Retry(deadline=30),
        )

        events = []
        ack_ids = []

        for received_message in response.received_messages:
            try:
                event_dict = json.loads(received_message.message.data.decode("utf-8"))
                event = EventEnvelope.model_validate(event_dict)
                events.append(event)
                ack_ids.append(received_message.ack_id)
            except Exception as e:
                logger.error(
                    "Failed to parse event",
                    extra={
                        "subscription": subscription,
                        "message_id": received_message.message.message_id,
                        "error": str(e),
                    },
                )

        # Acknowledge all successfully parsed messages
        if ack_ids:
            self.subscriber.acknowledge(
                request={
                    "subscription": subscription_path,
                    "ack_ids": ack_ids,
                }
            )

        logger.info(
            "Pulled messages from Pub/Sub",
            extra={
                "subscription": subscription,
                "messages_pulled": len(events),
            },
        )

        return events

    def close(self, timeout=10):
        """Close all subscriptions gracefully"""
        logger.info(f"Gracefully shutting down {len(self._subscriptions)} subscriptions...")

        # Cancel all futures
        for subscription, future in self._subscriptions.items():
            future.cancel()

        # Wait for completion with timeout
        import time
        start = time.time()
        while self._subscriptions and (time.time() - start < timeout):
            time.sleep(0.1)

        self._subscriptions.clear()
        logger.info("PubSubEventBus closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
