
"""
Service to process messages from the Pub/Sub Dead Letter Queue (DLQ).

This service subscribes to the DLQ subscription and logs failed events.
In a production system, this could be extended to send alerts, retry messages,
_or store them for manual review.
"""
import asyncio
import logging

from libs.gcp_adapters.pubsub_eventbus import PubSubEventBus
from libs.schemas.events import EventEnvelope

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def process_dlq_messages():
    """Subscribes to the DLQ and processes messages."""
    bus = PubSubEventBus()

    def handle_failed_event(event: EventEnvelope):
        """Callback to handle failed events from the DLQ."""
        logger.error(
            f"Failed event received from DLQ: {event.event_id}",
            extra={"event": event.model_dump_json()},
        )
        # In a real system, you might add alerting here:
        # send_alert(f"Critical event failed: {event.event_id}")

    logger.info("Starting DLQ processor...")
    subscription_name = "domain-events-dlq-subscription"  # This should match your Terraform config
    future = bus.subscribe(subscription_name, handle_failed_event)

    try:
        await asyncio.Future()  # Run forever
    except asyncio.CancelledError:
        logger.info("Shutting down DLQ processor...")
        future.cancel()
        bus.close()


if __name__ == "__main__":
    try:
        asyncio.run(process_dlq_messages())
    except KeyboardInterrupt:
        logger.info("DLQ processor stopped by user.")
