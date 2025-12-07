"""Configuration management - Environment variables and validation."""
import os
from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Config:
    """
    Application configuration from environment variables.

    Immutable configuration following Value Object pattern.
    """

    # Kafka configuration
    kafka_brokers: str
    kafka_topic: str
    kafka_group_id: str
    dlq_topic: str

    # Qdrant configuration
    qdrant_url: str
    collection_name: str

    # Embedding configuration
    embedding_model: str

    # Chunking configuration
    chunk_size: int
    chunk_overlap: int

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"chunk_overlap ({self.chunk_overlap}) must be < chunk_size ({self.chunk_size})"
            )

    @classmethod
    def from_env(cls) -> "Config":
        """
        Load configuration from environment variables.

        Returns:
            Config instance

        Raises:
            ValueError: On invalid or missing configuration
        """
        kafka_brokers = os.getenv("KAFKA_BROKERS", "redpanda:9092")
        kafka_topic = os.getenv("KAFKA_TOPIC", "items")
        kafka_group_id = os.getenv("KAFKA_GROUP_ID", "embedder-worker")
        dlq_topic = os.getenv("DLQ_TOPIC", "items-dlq")

        qdrant_url = os.getenv("QDRANT_URL", "http://qdrant:6333")
        collection_name = os.getenv("COLLECTION_NAME", "item_chunks")

        embedding_model = os.getenv(
            "EMB_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        )

        chunk_size = int(os.getenv("CHUNK_SIZE", "800"))
        chunk_overlap = int(os.getenv("CHUNK_OVERLAP", "100"))

        return cls(
            kafka_brokers=kafka_brokers,
            kafka_topic=kafka_topic,
            kafka_group_id=kafka_group_id,
            dlq_topic=dlq_topic,
            qdrant_url=qdrant_url,
            collection_name=collection_name,
            embedding_model=embedding_model,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
