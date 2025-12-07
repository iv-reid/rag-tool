"""
Kafka Producer Configuration

Singleton producer for publishing events.
"""

import os
from functools import lru_cache

from libs.eventbus import EventProducer, ProducerConfig

from shared.logging_config import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_kafka_producer() -> EventProducer:
    """
    Get Kafka producer singleton.

    Returns cached instance on subsequent calls.
    """
    config = ProducerConfig(
        bootstrap_servers=os.getenv("KAFKA_BROKERS", "localhost:19092"),
        client_id="api-command-producer",
        acks="all",
        retries=3,
    )

    producer = EventProducer(config)
    logger.info("kafka_producer_initialized", bootstrap_servers=config.bootstrap_servers)

    return producer
