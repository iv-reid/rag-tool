"""Qdrant Vector Store Client"""

import asyncio
from typing import Any, Dict, List, Optional

from qdrant_client import QdrantClient as QdrantSDK
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from shared.logging_config import get_logger

logger = get_logger(__name__)


class QdrantService:
    """
    Qdrant vector store operations.

    Supports collection management, point upsert, and filtered search.
    """

    def __init__(self, url: str):
        """
        Initialize Qdrant client.

        Args:
            url: Qdrant server URL (e.g., http://localhost:6333)
        """
        self.client = QdrantSDK(url=url)
        logger.info("qdrant_client_initialized", url=url)

    def create_collection(self, collection_name: str, vector_size: int):
        """
        Create collection if it doesn't exist.

        Args:
            collection_name: Name of collection
            vector_size: Dimension of vectors
        """
        try:
            # Check if collection exists
            collections = self.client.get_collections().collections
            exists = any(c.name == collection_name for c in collections)

            if not exists:
                self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
                )
                logger.info(
                    "collection_created",
                    collection=collection_name,
                    vector_size=vector_size,
                )
            else:
                logger.info("collection_exists", collection=collection_name)

        except Exception as e:
            logger.error(
                "collection_create_failed",
                collection=collection_name,
                error=str(e),
            )
            raise

    async def upsert_point(
        self,
        collection_name: str,
        point_id: str,
        vector: List[float],
        payload: Dict[str, Any],
    ):
        """
        Upsert a single point to collection.

        Args:
            collection_name: Target collection
            point_id: Unique point ID
            vector: Embedding vector
            payload: Metadata payload
        """
        try:
            point = PointStruct(id=point_id, vector=vector, payload=payload)

            await asyncio.to_thread(
                lambda: self.client.upsert(
                    collection_name=collection_name,
                    points=[point],
                )
            )

            logger.debug(
                "point_upserted",
                collection=collection_name,
                point_id=point_id,
            )

        except Exception as e:
            logger.error(
                "point_upsert_failed",
                collection=collection_name,
                point_id=point_id,
                error=str(e),
            )
            raise

    async def search(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors with optional metadata filters.

        Args:
            collection_name: Collection to search
            query_vector: Query embedding
            limit: Max results to return
            filters: Optional metadata filters (e.g., {"client_id": "client_123"})

        Returns:
            List of search results with id, score, and payload
        """
        try:
            # Build Qdrant filter if provided
            qdrant_filter = None
            if filters:
                conditions = [
                    FieldCondition(key=key, match=MatchValue(value=value))
                    for key, value in filters.items()
                ]
                qdrant_filter = Filter(must=conditions)

            results = await asyncio.to_thread(
                lambda: self.client.search(
                    collection_name=collection_name,
                    query_vector=query_vector,
                    query_filter=qdrant_filter,
                    limit=limit,
                )
            )

            logger.info(
                "search_completed",
                collection=collection_name,
                result_count=len(results),
                filters=filters,
            )

            # Convert to dict format
            return [
                {
                    "id": str(result.id),
                    "score": result.score,
                    **result.payload,
                }
                for result in results
            ]

        except Exception as e:
            logger.error(
                "search_failed",
                collection=collection_name,
                error=str(e),
            )
            raise

    async def delete_points(self, collection_name: str, point_ids: List[str]) -> None:
        """
        Delete points by ID.

        Args:
            collection_name: Target collection
            point_ids: List of point IDs to delete
        """
        try:
            await asyncio.to_thread(
                lambda: self.client.delete(
                    collection_name=collection_name,
                    points_selector=point_ids,
                )
            )

            logger.info(
                "points_deleted",
                collection=collection_name,
                count=len(point_ids),
            )

        except Exception as e:
            logger.error(
                "delete_failed",
                collection=collection_name,
                error=str(e),
            )
            raise
