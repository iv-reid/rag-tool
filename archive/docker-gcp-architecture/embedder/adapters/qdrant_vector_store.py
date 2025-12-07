"""Qdrant vector store adapter - implements VectorStore port."""
import logging
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
from qdrant_client.http.exceptions import UnexpectedResponse

from embedder.domain.models import EmbeddedChunk
from embedder.ports.vector_store import VectorStore, VectorStoreError

logger = logging.getLogger(__name__)


class QdrantVectorStore(VectorStore):
    """
    Qdrant implementation of VectorStore port.

    This adapter wraps Qdrant client with our domain interface.
    Following Adapter pattern and Dependency Inversion Principle.
    """

    def __init__(self, url: str) -> None:
        """
        Initialize Qdrant client.

        Args:
            url: Qdrant server URL

        Raises:
            VectorStoreError: On connection failure
        """
        self._url = url

        try:
            self._client = QdrantClient(url=url)
            logger.info(f"Qdrant client initialized: url={url}")
        except Exception as e:
            raise VectorStoreError(f"Failed to connect to Qdrant at {url}: {e}") from e

    def initialize_collection(self, collection_name: str, vector_dimension: int) -> None:
        """
        Initialize Qdrant collection with proper configuration.

        Recreates collection if it exists to ensure clean state.

        Args:
            collection_name: Name of the collection
            vector_dimension: Dimension of embedding vectors

        Raises:
            VectorStoreError: On initialization failure
        """
        try:
            logger.info(
                f"Initializing Qdrant collection: {collection_name}, dim={vector_dimension}"
            )

            self._client.recreate_collection(
                collection_name=collection_name,
                vectors_config=qm.VectorParams(
                    size=vector_dimension,
                    distance=qm.Distance.COSINE,
                ),
            )

            logger.info(f"Collection {collection_name} initialized successfully")
        except UnexpectedResponse as e:
            # Some UnexpectedResponse test doubles may not implement __str__
            status = getattr(e, "status_code", None)
            reason = getattr(e, "reason_phrase", None)
            msg = f"status={status}, reason={reason}" if status or reason else str(e)
            raise VectorStoreError(
                f"Failed to initialize collection {collection_name}: {msg}"
            ) from e

    def upsert_chunks(self, collection_name: str, chunks: list[EmbeddedChunk]) -> None:
        """
        Upsert embedded chunks to Qdrant (idempotent).

        Uses deterministic IDs (item_id:chunk_id) for idempotency.

        Args:
            collection_name: Target collection
            chunks: List of embedded chunks to upsert

        Raises:
            VectorStoreError: On upsert failure
        """
        if not chunks:
            return

        try:
            points: list[qm.PointStruct] = []

            for embedded in chunks:
                chunk = embedded.chunk
                point_id = f"{chunk.item_id}:{chunk.chunk_id}"

                payload: dict[str, Any] = {
                    "item_id": chunk.item_id,
                    "chunk_id": chunk.chunk_id,
                    "kind": chunk.kind,
                    "path": chunk.path,
                    "version": chunk.version,
                    "ts": chunk.ts.isoformat(),
                    "text": chunk.text,
                }

                # Add optional fields
                if chunk.title:
                    payload["title"] = chunk.title
                if chunk.lang:
                    payload["lang"] = chunk.lang

                points.append(
                    qm.PointStruct(
                        id=point_id,
                        vector=embedded.vector,
                        payload=payload,
                    )
                )

            self._client.upsert(collection_name=collection_name, points=points)

            logger.debug(f"Upserted {len(points)} chunks to {collection_name}")
        except UnexpectedResponse as e:
            status = getattr(e, "status_code", None)
            reason = getattr(e, "reason_phrase", None)
            msg = f"status={status}, reason={reason}" if status or reason else str(e)
            raise VectorStoreError(f"Failed to upsert chunks: {msg}") from e

    def delete_chunks_by_item(self, collection_name: str, item_id: str) -> None:
        """
        Delete all chunks for a given item ID.

        Args:
            collection_name: Target collection
            item_id: Item ID to delete

        Raises:
            VectorStoreError: On deletion failure
        """
        try:
            self._client.delete(
                collection_name=collection_name,
                points_selector=qm.FilterSelector(
                    filter=qm.Filter(
                        must=[
                            qm.FieldCondition(
                                key="item_id",
                                match=qm.MatchValue(value=item_id),
                            )
                        ]
                    )
                ),
            )
            logger.debug(f"Deleted chunks for item {item_id} from {collection_name}")
        except UnexpectedResponse as e:
            status = getattr(e, "status_code", None)
            reason = getattr(e, "reason_phrase", None)
            msg = f"status={status}, reason={reason}" if status or reason else str(e)
            raise VectorStoreError(
                f"Failed to delete chunks for item {item_id}: {msg}"
            ) from e

    def close(self) -> None:
        """Close Qdrant client connection."""
        try:
            self._client.close()
            logger.info("Qdrant client closed")
        except Exception as e:
            logger.warning(f"Error closing Qdrant client: {e}")
