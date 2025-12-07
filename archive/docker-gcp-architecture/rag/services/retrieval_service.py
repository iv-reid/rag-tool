"""Retrieval service - Handles document retrieval and filtering."""
import logging

from rag.domain.errors import RetrievalError
from rag.domain.models import DocumentChunk, Query
from rag.ports.embedder import Embedder
from rag.ports.repository import ItemRepository
from rag.ports.vector_store import VectorStore

logger = logging.getLogger(__name__)


class RetrievalService:
    """Service for retrieving relevant documents.

    This service coordinates vector search with ACL filtering
    from the repository layer.
    """

    def __init__(
        self,
        vector_store: VectorStore,
        repository: ItemRepository,
        embedder: Embedder,
    ) -> None:
        """Initialize retrieval service.

        Args:
            vector_store: Vector store adapter
            repository: Item repository adapter
            embedder: Text embedder adapter
        """
        self._vector_store = vector_store
        self._repository = repository
        self._embedder = embedder

    async def retrieve(
        self, query: Query, use_acl_filter: bool = True
    ) -> list[DocumentChunk]:
        """Retrieve relevant documents for query.

        This implements a two-stage retrieval:
        1. Get accessible item IDs from repository (ACL filtering)
        2. Perform vector search with filters
        3. Apply post-filtering for ACL if needed

        Args:
            query: Query object with text and filters
            use_acl_filter: Whether to apply ACL filtering

        Returns:
            List of relevant document chunks ordered by score
        """
        logger.info(
            f"Retrieving documents for query: '{query.text[:50]}...' "
            f"(kind={query.kind}, lang={query.lang}, k={query.top_k})"
        )

        # Get accessible item IDs (ACL filtering at DB level)
        accessible_ids = None
        if use_acl_filter:
            if not query.client_id:
                raise RetrievalError(
                    "client_id is required to enforce access controls"
                )

            accessible_ids = await self._repository.get_accessible_item_ids(
                client_id=query.client_id,
                project_id=query.project_id,
                kind=query.kind,
                limit=1000,
            )
            logger.info(f"Found {len(accessible_ids)} accessible items")

        # Embed query
        query_vector = self._embedder.embed_query(query.text)

        # Perform vector search with filters
        # Fetch more results to account for ACL post-filtering
        fetch_k = query.top_k * 2 if use_acl_filter else query.top_k
        chunks = await self._vector_store.search(
            query_vector=query_vector,
            top_k=fetch_k,
            kind_filter=query.kind,
            lang_filter=query.lang,
            client_filter=query.client_id,
            project_filter=query.project_id,
        )

        # Apply ACL post-filtering if needed
        if use_acl_filter and accessible_ids:
            chunks = [
                chunk for chunk in chunks if chunk.item_id in accessible_ids
            ]

        # Return top K results
        result = chunks[: query.top_k]
        logger.info(f"Retrieved {len(result)} chunks for query")

        return result
