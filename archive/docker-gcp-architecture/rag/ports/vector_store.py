"""Vector store port - Abstract interface for vector search."""
from typing import Protocol

from rag.domain.models import DocumentChunk


class VectorStore(Protocol):
    """Port for vector similarity search.

    Implementations must be adapter-specific (e.g., Qdrant, Pinecone, pgvector).
    """

    async def search(
        self,
        query_vector: list[float],
        top_k: int = 8,
        kind_filter: str | None = None,
        lang_filter: str | None = None,
        client_filter: str | None = None,
        project_filter: str | None = None,
    ) -> list[DocumentChunk]:
        """Perform vector similarity search.

        Args:
            query_vector: Query embedding vector
            top_k: Number of top results to return
            kind_filter: Optional filter by kind
            lang_filter: Optional filter by language

        Returns:
            List of document chunks ordered by relevance score
        """
        ...
