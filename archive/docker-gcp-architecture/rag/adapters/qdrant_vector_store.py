"""Qdrant vector store adapter with async support."""
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models as qm

from rag.domain.errors import RetrievalError
from rag.domain.models import DocumentChunk, ItemMetadata


class QdrantVectorStore:
    """Qdrant adapter for vector similarity search.

    This adapter implements the VectorStore port using Qdrant's async client.
    """

    def __init__(self, url: str, collection_name: str = "item_chunks") -> None:
        """Initialize Qdrant client.

        Args:
            url: Qdrant server URL
            collection_name: Name of the collection
        """
        self._client = AsyncQdrantClient(url=url)
        self._collection = collection_name

    async def search(
        self,
        query_vector: list[float],
        top_k: int = 8,
        kind_filter: str | None = None,
        lang_filter: str | None = None,
        client_filter: str | None = None,
        project_filter: str | None = None,
    ) -> list[DocumentChunk]:
        """Perform vector similarity search in Qdrant.

        Args:
            query_vector: Query embedding
            top_k: Number of results
            kind_filter: Optional kind filter
            lang_filter: Optional language filter

        Returns:
            List of document chunks with scores

        Raises:
            RetrievalError: If search fails
        """
        try:
            # Build filter conditions
            filter_conditions = self._build_filter(
                kind_filter, lang_filter, client_filter, project_filter
            )

            # Perform search with increased limit for post-filtering
            hits = await self._client.search(
                collection_name=self._collection,
                query_vector=query_vector,
                limit=top_k * 2,  # Fetch more for ACL filtering
                query_filter=filter_conditions,
            )

            # Convert to domain models
            chunks = []
            for hit in hits:
                try:
                    chunk = self._hit_to_chunk(hit)
                    chunks.append(chunk)
                except Exception as e:
                    # Log and skip malformed results
                    continue

            return chunks

        except Exception as e:
            raise RetrievalError(f"Qdrant search failed: {e}") from e

    def _build_filter(
        self,
        kind: str | None,
        lang: str | None,
        client_id: str | None,
        project_id: str | None,
    ) -> qm.Filter | None:
        """Build Qdrant filter from parameters.

        Args:
            kind: Optional kind filter
            lang: Optional language filter

        Returns:
            Qdrant Filter or None
        """
        conditions = []

        if kind:
            conditions.append(
                qm.FieldCondition(key="kind", match=qm.MatchValue(value=kind))
            )

        if lang:
            conditions.append(
                qm.FieldCondition(key="lang", match=qm.MatchValue(value=lang))
            )

        if client_id:
            conditions.append(
                qm.FieldCondition(key="client_id", match=qm.MatchValue(value=client_id))
            )

        if project_id:
            conditions.append(
                qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id))
            )

        return qm.Filter(must=conditions) if conditions else None

    def _hit_to_chunk(self, hit: Any) -> DocumentChunk:
        """Convert Qdrant hit to DocumentChunk.

        Args:
            hit: Qdrant search hit

        Returns:
            DocumentChunk domain object
        """
        payload = hit.payload

        metadata = ItemMetadata(
            item_id=str(payload["item_id"]),
            path=str(payload.get("path", "")),
            kind=str(payload.get("kind", "")),
            lang=payload.get("lang"),
            title=payload.get("title"),
        )

        return DocumentChunk(
            item_id=str(payload["item_id"]),
            chunk_id=int(payload["chunk_id"]),
            text=str(payload["text"]),
            metadata=metadata,
            score=float(hit.score),
        )
