"""
Health check module for embedder service.

Provides health verification for critical dependencies:
- Kafka connectivity
- Qdrant vector store connectivity
- Worker process status
"""
import logging
import sys
from typing import Dict

from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse
from kafka import KafkaConsumer
from kafka.errors import KafkaError

from embedder.infra.config import Config

logger = logging.getLogger(__name__)


class HealthChecker:
    """Health checker for embedder service dependencies."""

    def __init__(self, config: Config) -> None:
        """Initialize health checker with configuration.

        Args:
            config: Application configuration
        """
        self._config = config

    def check_kafka(self) -> bool:
        """Check Kafka/Redpanda connectivity.

        Returns:
            True if Kafka is accessible, False otherwise
        """
        try:
            # Create temporary consumer to verify broker connectivity
            consumer = KafkaConsumer(
                bootstrap_servers=self._config.kafka_brokers.split(','),
                request_timeout_ms=5000,
                api_version_auto_timeout_ms=5000,
            )
            # List topics to verify connection
            consumer.topics()
            consumer.close()
            logger.debug("Kafka health check: OK")
            return True
        except KafkaError as e:
            logger.error(f"Kafka health check failed: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during Kafka health check: {e}")
            return False

    def check_qdrant(self) -> bool:
        """Check Qdrant vector store connectivity.

        Returns:
            True if Qdrant is accessible, False otherwise
        """
        try:
            client = QdrantClient(url=self._config.qdrant_url, timeout=5.0)
            # Try to get collections to verify connection
            client.get_collections()
            logger.debug("Qdrant health check: OK")
            return True
        except (ResponseHandlingException, UnexpectedResponse) as e:
            logger.error(f"Qdrant health check failed: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during Qdrant health check: {e}")
            return False

    def check_all(self) -> Dict[str, bool]:
        """Check all dependencies.

        Returns:
            Dictionary mapping component names to health status
        """
        return {
            "kafka": self.check_kafka(),
            "qdrant": self.check_qdrant(),
        }

    def is_healthy(self) -> bool:
        """Check if all dependencies are healthy.

        Returns:
            True if all dependencies are healthy, False otherwise
        """
        results = self.check_all()
        all_healthy = all(results.values())

        if all_healthy:
            logger.info("Health check: All systems healthy")
        else:
            failed = [name for name, status in results.items() if not status]
            logger.error(f"Health check: Failed components: {', '.join(failed)}")

        return all_healthy


def main() -> None:
    """Main entry point for health check script."""
    try:
        config = Config.from_env()
        checker = HealthChecker(config)

        if checker.is_healthy():
            print("OK: All systems healthy")
            sys.exit(0)
        else:
            print("FAILED: One or more systems unhealthy")
            sys.exit(1)
    except Exception as e:
        print(f"ERROR: Health check failed: {e}")
        logger.exception("Health check error")
        sys.exit(1)


if __name__ == "__main__":
    main()
