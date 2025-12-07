"""Vector store port - abstract interface for vector database operations."""
from abc import ABC, abstractmethod

from embedder.domain.models import EmbeddedChunk


class VectorStore(ABC):
    """
    Abstract port for vector database operations.

    This interface isolates domain logic from Qdrant implementation details.
    Following Dependency Inversion Principle (DIP).
    """

    @abstractmethod
    def initialize_collection(self, collection_name: str, vector_dimension: int) -> None:
        """
        Initialize vector collection with proper configuration.

        Args:
            collection_name: Name of the collection
            vector_dimension: Dimension of embedding vectors

        Raises:
            VectorStoreError: On initialization failure
        """
        ...

    @abstractmethod
    def upsert_chunks(self, collection_name: str, chunks: list[EmbeddedChunk]) -> None:
        """
        Upsert embedded chunks to vector store (idempotent).

        Uses version-based idempotency: same item+version = same result.

        Args:
            collection_name: Target collection
            chunks: List of embedded chunks to upsert

        Raises:
            VectorStoreError: On upsert failure
        """
        ...

    @abstractmethod
    def delete_chunks_by_item(self, collection_name: str, item_id: str) -> None:
        """
        Delete all chunks for a given item ID.

        Args:
            collection_name: Target collection
            item_id: Item ID to delete

        Raises:
            VectorStoreError: On deletion failure
        """
        ...

    @abstractmethod
    def close(self) -> None:
        """Close vector store connection cleanly."""
        ...


class VectorStoreError(Exception):
    """Base exception for vector store errors."""

    pass
