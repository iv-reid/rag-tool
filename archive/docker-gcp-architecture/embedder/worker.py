"""
Embedder Worker - Main entry point for the embedding service.

This service consumes item events from Kafka, chunks text, generates embeddings,
and stores them in Qdrant for vector search.

Clean Architecture Layers:
- Domain: Pure business logic (chunking, text extraction)
- Ports: Abstract interfaces for external dependencies
- Adapters: Concrete implementations (Kafka, Qdrant, Sentence-Transformers)
- Use Cases: Application orchestration with retry logic
- Infrastructure: Configuration and initialization
"""
import logging
import signal
import sys
from typing import Any

from embedder.domain.models import ChunkingConfig
from embedder.adapters.kafka_consumer import KafkaEventConsumer
from embedder.adapters.sentence_transformer_embedder import SentenceTransformerEmbedder
from embedder.adapters.qdrant_vector_store import QdrantVectorStore
from embedder.adapters.kafka_dlq_producer import KafkaDLQProducer
from embedder.usecases.process_event import ProcessEventUseCase
from embedder.infra.config import Config
from embedder.infra.logging_config import setup_logging

logger = logging.getLogger(__name__)


class EmbedderWorker:
    """
    Main worker orchestrating the embedding pipeline.

    Follows Clean Architecture principles with clear separation of concerns.
    """

    def __init__(self, config: Config) -> None:
        """
        Initialize worker with configuration.

        Args:
            config: Application configuration
        """
        self._config = config
        self._running = True

        # Initialize adapters (Dependency Injection)
        logger.info("Initializing adapters...")

        self._embedder = SentenceTransformerEmbedder(config.embedding_model)
        self._vector_store = QdrantVectorStore(config.qdrant_url)
        self._dlq_producer = KafkaDLQProducer(config.kafka_brokers, config.dlq_topic)
        self._consumer = KafkaEventConsumer(
            config.kafka_brokers,
            config.kafka_topic,
            config.kafka_group_id,
            auto_commit=False,
        )

        # Initialize vector collection
        logger.info("Initializing vector collection...")
        self._vector_store.initialize_collection(
            config.collection_name, self._embedder.get_dimension()
        )

        # Create use case with dependencies
        chunking_config = ChunkingConfig(
            chunk_size=config.chunk_size,
            overlap=config.chunk_overlap,
        )

        self._process_event = ProcessEventUseCase(
            embedder=self._embedder,
            vector_store=self._vector_store,
            dlq_producer=self._dlq_producer,
            chunking_config=chunking_config,
            collection_name=config.collection_name,
        )

        logger.info("Worker initialized successfully")

    def run(self) -> None:
        """
        Run the main event processing loop.

        Consumes events, processes them, and commits offsets.
        """
        logger.info("Starting event processing loop...")

        try:
            for event in self._consumer.consume():
                if not self._running:
                    logger.info("Shutdown signal received, stopping...")
                    break

                try:
                    # Process event through use case
                    # Note: We need the raw event for DLQ, so we'll need to refactor
                    # the consumer to provide it
                    raw_event: dict[str, Any] = {
                        "event_type": event.event_type,
                        "id": event.id,
                        "parent_id": event.parent_id,
                        "path": event.path,
                        "kind": event.kind,
                        "metadata": event.metadata,
                        "data": event.data,
                        "version": event.version,
                        "ts": event.ts.isoformat(),
                    }

                    self._process_event.execute(event, raw_event)

                    # Commit offset after successful processing
                    self._consumer.commit()

                except Exception as e:
                    logger.error(f"Error processing event: {e}", exc_info=True)
                    # Don't commit - event will be retried
                    continue

        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            self._shutdown()

    def _shutdown(self) -> None:
        """Clean shutdown of all resources."""
        logger.info("Shutting down worker...")

        try:
            self._consumer.close()
            self._dlq_producer.close()
            self._vector_store.close()
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")

        logger.info("Worker shutdown complete")

    def handle_signal(self, signum: int, frame: Any) -> None:
        """
        Handle shutdown signals gracefully.

        Args:
            signum: Signal number
            frame: Current stack frame
        """
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self._running = False


def main() -> None:
    """Main entry point."""
    # Setup logging
    setup_logging(level="INFO")

    logger.info("Starting Embedder Worker...")

    try:
        # Load configuration
        config = Config.from_env()
        logger.info(f"Configuration loaded: topic={config.kafka_topic}, "
                    f"model={config.embedding_model}, "
                    f"chunk_size={config.chunk_size}")

        # Create and run worker
        worker = EmbedderWorker(config)

        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGTERM, worker.handle_signal)
        signal.signal(signal.SIGINT, worker.handle_signal)

        worker.run()

    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
