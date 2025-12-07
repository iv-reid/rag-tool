"""
Dead Letter Queue (DLQ) Handler

Provides reliable error handling for failed events:
- Routes failed events to dedicated DLQ topics
- Captures retry metadata and error context
- Preserves original event data for debugging
- Integrates with OpenTelemetry tracing
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from opentelemetry import trace

from libs.eventbus.producer import EventProducer, ProducerConfig
from shared.exceptions import EventPublishError
from shared.logging_config import get_logger

logger = get_logger(__name__)
tracer = trace.get_tracer(__name__)


@dataclass
class DLQConfig:
    """Dead Letter Queue configuration"""

    dlq_topic_prefix: str = "dlq"
    max_retries: int = 3
    include_stack_trace: bool = True
    bootstrap_servers: str = "localhost:19092"
    client_id: str = "agency-os-dlq-handler"


class DLQHandler:
    """
    Handler for routing failed events to Dead Letter Queue topics.

    Events that fail processing are sent to DLQ topics with the naming convention:
    dlq.{domain}.{original_topic}

    Example:
        config = DLQConfig(bootstrap_servers="localhost:19092")
        dlq = DLQHandler(config)

        try:
            process_event(event)
        except Exception as e:
            dlq.send_to_dlq(
                event=event,
                original_topic="crm.accounts",
                error=e,
                attempt_count=1
            )
    """

    def __init__(self, config: DLQConfig) -> None:
        """Initialize the DLQ handler.

        Args:
            config: DLQ configuration
        """
        self.config = config

        # Initialize producer for DLQ messages
        producer_config = ProducerConfig(
            bootstrap_servers=config.bootstrap_servers,
            client_id=config.client_id,
        )
        self.producer = EventProducer(producer_config)

        logger.info(
            "dlq_handler_initialized",
            dlq_topic_prefix=config.dlq_topic_prefix,
            max_retries=config.max_retries,
        )

    def send_to_dlq(
        self,
        event: Dict[str, Any],
        original_topic: str,
        error: Exception,
        attempt_count: int = 1,
        additional_context: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Send a failed event to the Dead Letter Queue.

        Args:
            event: The original event that failed processing
            original_topic: The topic the event was consumed from
            error: The exception that caused the failure
            attempt_count: Number of processing attempts made
            additional_context: Optional additional context to include

        Raises:
            EventPublishError: If sending to DLQ fails
        """
        with tracer.start_as_current_span("send_to_dlq") as span:
            span.set_attribute("dlq.original_topic", original_topic)
            span.set_attribute("dlq.attempt_count", attempt_count)
            span.set_attribute("dlq.error_type", type(error).__name__)
            span.set_attribute("event.type", event.get("type", "unknown"))
            span.set_attribute("event.id", event.get("event_id", "unknown"))

            # Determine DLQ topic name
            dlq_topic = self._get_dlq_topic(original_topic)

            # Build DLQ event with metadata
            dlq_event = self._build_dlq_event(
                event=event,
                original_topic=original_topic,
                error=error,
                attempt_count=attempt_count,
                additional_context=additional_context,
            )

            try:
                # Publish to DLQ topic
                self.producer.publish(
                    topic=dlq_topic,
                    event=dlq_event,
                    partition_key=event.get("aggregate", {}).get("id")
                    or event.get("event_id"),
                )

                logger.warning(
                    "event_sent_to_dlq",
                    dlq_topic=dlq_topic,
                    original_topic=original_topic,
                    event_type=event.get("type"),
                    event_id=event.get("event_id"),
                    attempt_count=attempt_count,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )

                span.set_attribute("dlq.topic", dlq_topic)

            except EventPublishError as e:
                logger.error(
                    "dlq_publish_failed",
                    dlq_topic=dlq_topic,
                    original_topic=original_topic,
                    event_id=event.get("event_id"),
                    error=str(e),
                )
                span.set_attribute("error", True)
                span.set_attribute("error.message", str(e))
                raise

    def _get_dlq_topic(self, original_topic: str) -> str:
        """Generate DLQ topic name from original topic.

        Args:
            original_topic: Original topic name (e.g., "crm.accounts")

        Returns:
            DLQ topic name (e.g., "dlq.crm.accounts")
        """
        return f"{self.config.dlq_topic_prefix}.{original_topic}"

    def _build_dlq_event(
        self,
        event: Dict[str, Any],
        original_topic: str,
        error: Exception,
        attempt_count: int,
        additional_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Build DLQ event with metadata and error context.

        Args:
            event: Original event
            original_topic: Original topic name
            error: Exception that caused the failure
            attempt_count: Number of attempts made
            additional_context: Additional context to include

        Returns:
            DLQ event dictionary
        """
        import traceback

        # Extract stack trace if enabled
        stack_trace = None
        if self.config.include_stack_trace:
            stack_trace = "".join(
                traceback.format_exception(type(error), error, error.__traceback__)
            )

        # Build error metadata
        error_metadata = {
            "error_type": type(error).__name__,
            "error_message": str(error),
            "stack_trace": stack_trace,
            "attempt_count": attempt_count,
            "max_retries": self.config.max_retries,
            "is_retryable": self._is_retryable(error, attempt_count),
        }

        # Add error details if available
        if hasattr(error, "details"):
            error_metadata["error_details"] = error.details

        # Build DLQ metadata
        dlq_metadata = {
            "original_topic": original_topic,
            "dlq_timestamp": datetime.now(timezone.utc).isoformat(),
            "dlq_reason": "processing_failed",
        }

        # Add additional context if provided
        if additional_context:
            dlq_metadata["additional_context"] = additional_context

        # Preserve original event metadata if present
        original_metadata = event.get("_metadata", {})

        # Build complete DLQ event
        dlq_event = {
            "event_id": event.get("event_id"),
            "type": f"dlq.{event.get('type', 'unknown')}",
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "correlation_id": event.get("correlation_id"),
            "aggregate": event.get("aggregate", {}),
            "data": {
                "original_event": event,
                "error": error_metadata,
                "dlq": dlq_metadata,
                "original_metadata": original_metadata,
            },
        }

        return dlq_event

    def _is_retryable(self, error: Exception, attempt_count: int) -> bool:
        """Determine if the error is retryable.

        Args:
            error: The exception
            attempt_count: Current attempt count

        Returns:
            True if the error should be retried, False otherwise
        """
        from shared.exceptions import is_retryable

        # Check if max retries exceeded
        if attempt_count >= self.config.max_retries:
            return False

        # Use shared exception utility to check if retryable
        return is_retryable(error)

    def should_retry(self, dlq_event: Dict[str, Any]) -> bool:
        """Check if a DLQ event should be retried.

        Args:
            dlq_event: DLQ event to check

        Returns:
            True if the event should be retried, False otherwise
        """
        error_data = dlq_event.get("data", {}).get("error", {})
        return error_data.get("is_retryable", False)

    def extract_original_event(self, dlq_event: Dict[str, Any]) -> Dict[str, Any]:
        """Extract the original event from a DLQ event.

        Args:
            dlq_event: DLQ event

        Returns:
            Original event dictionary
        """
        return dlq_event.get("data", {}).get("original_event", {})

    def get_retry_count(self, dlq_event: Dict[str, Any]) -> int:
        """Get the retry count from a DLQ event.

        Args:
            dlq_event: DLQ event

        Returns:
            Number of retry attempts
        """
        return dlq_event.get("data", {}).get("error", {}).get("attempt_count", 0)

    def get_error_info(self, dlq_event: Dict[str, Any]) -> Dict[str, Any]:
        """Get error information from a DLQ event.

        Args:
            dlq_event: DLQ event

        Returns:
            Error metadata dictionary
        """
        return dlq_event.get("data", {}).get("error", {})

    def close(self) -> None:
        """Close the DLQ handler and clean up resources."""
        if self.producer:
            self.producer.close()
            logger.info("dlq_handler_closed")


class DLQRetryHandler:
    """
    Handler for retrying events from the Dead Letter Queue.

    Monitors DLQ topics and automatically retries events based on retry policy.

    Example:
        retry_config = DLQConfig(
            bootstrap_servers="localhost:19092",
            max_retries=3
        )
        retry_handler = DLQRetryHandler(retry_config)

        # Retry a specific DLQ event
        retry_handler.retry_event(dlq_event, original_handler)
    """

    def __init__(self, config: DLQConfig) -> None:
        """Initialize the retry handler.

        Args:
            config: DLQ configuration
        """
        self.config = config
        self.dlq_handler = DLQHandler(config)

        # Initialize producer for retrying events
        producer_config = ProducerConfig(
            bootstrap_servers=config.bootstrap_servers,
            client_id=f"{config.client_id}-retry",
        )
        self.producer = EventProducer(producer_config)

        logger.info("dlq_retry_handler_initialized")

    def retry_event(
        self,
        dlq_event: Dict[str, Any],
        original_topic: str,
    ) -> None:
        """Retry a DLQ event by republishing to the original topic.

        Args:
            dlq_event: The DLQ event to retry
            original_topic: The original topic to republish to

        Raises:
            EventPublishError: If retry publishing fails
        """
        with tracer.start_as_current_span("retry_dlq_event") as span:
            span.set_attribute("dlq.original_topic", original_topic)
            span.set_attribute("event.type", dlq_event.get("type"))
            span.set_attribute("event.id", dlq_event.get("event_id"))

            # Extract original event
            original_event = self.dlq_handler.extract_original_event(dlq_event)
            retry_count = self.dlq_handler.get_retry_count(dlq_event)

            span.set_attribute("dlq.retry_count", retry_count)

            # Check if should retry
            if not self.dlq_handler.should_retry(dlq_event):
                logger.warning(
                    "dlq_event_not_retryable",
                    event_id=dlq_event.get("event_id"),
                    retry_count=retry_count,
                    max_retries=self.config.max_retries,
                )
                return

            try:
                # Republish to original topic
                self.producer.publish(
                    topic=original_topic,
                    event=original_event,
                    partition_key=original_event.get("aggregate", {}).get("id")
                    or original_event.get("event_id"),
                )

                logger.info(
                    "dlq_event_retried",
                    original_topic=original_topic,
                    event_type=original_event.get("type"),
                    event_id=original_event.get("event_id"),
                    retry_count=retry_count,
                )

            except EventPublishError as e:
                logger.error(
                    "dlq_retry_failed",
                    original_topic=original_topic,
                    event_id=original_event.get("event_id"),
                    error=str(e),
                )
                span.set_attribute("error", True)
                span.set_attribute("error.message", str(e))
                raise

    def close(self) -> None:
        """Close the retry handler and clean up resources."""
        if self.producer:
            self.producer.close()
        if self.dlq_handler:
            self.dlq_handler.close()
        logger.info("dlq_retry_handler_closed")
