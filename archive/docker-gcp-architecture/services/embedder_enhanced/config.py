"""Configuration for Enhanced Embedder Service"""

import os
from dataclasses import dataclass


@dataclass
class Config:
    """Enhanced Embedder configuration"""

    kafka_brokers: str
    qdrant_url: str
    embedding_model: str
    chunk_size: int
    chunk_overlap: int

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables"""
        return cls(
            kafka_brokers=os.getenv("KAFKA_BROKERS", "localhost:19092"),
            qdrant_url=os.getenv("QDRANT_URL", "http://localhost:6333"),
            embedding_model=os.getenv("EMB_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            chunk_size=int(os.getenv("CHUNK_SIZE", "600")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "100")),
        )
