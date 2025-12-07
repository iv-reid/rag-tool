"""Configuration management - Environment-driven settings."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Application configuration from environment variables."""

    # Database
    database_url: str

    # Qdrant
    qdrant_url: str
    qdrant_collection: str

    # Ollama
    ollama_url: str
    llm_model: str

    # Embedding
    embedding_model: str

    # RAG
    top_k: int
    use_reranking: bool
    max_concurrent_llm: int

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables.

        Returns:
            Config instance

        Raises:
            ValueError: If required environment variables are missing
        """
        database_url = os.getenv("DATABASE_URL")
        if not database_url:
            raise ValueError("DATABASE_URL environment variable is required")

        return cls(
            database_url=database_url,
            qdrant_url=os.getenv("QDRANT_URL", "http://qdrant:6333"),
            qdrant_collection=os.getenv("QDRANT_COLLECTION", "item_chunks"),
            ollama_url=os.getenv("OLLAMA_URL", "http://ollama:11434"),
            llm_model=os.getenv("LLM", "llama3.1"),
            embedding_model=os.getenv(
                "EMB_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
            ),
            top_k=int(os.getenv("TOPK", "8")),
            use_reranking=os.getenv("USE_RERANK", "true").lower() == "true",
            max_concurrent_llm=int(os.getenv("MAX_CONCURRENT_LLM", "5")),
        )
