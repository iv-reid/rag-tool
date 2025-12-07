"""
Google Vertex AI Vector Search Adapter.

Replaces Qdrant with Vertex AI Matching Engine for vector similarity search.
Maintains compatibility with existing embedding pipeline.
"""
import logging
import os
from typing import Any, Optional
import uuid
import asyncio

from google.cloud import aiplatform
from google.cloud.aiplatform import MatchingEngineIndex, MatchingEngineIndexEndpoint

logger = logging.getLogger(__name__)


class VertexVectorSearch:
    """
    Vertex AI Vector Search (Matching Engine) implementation.

    Replaces Qdrant for vector storage and similarity search.
    Supports privacy-aware filtering with restricts/namespaces.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        location: str = "us-central1",
        index_id: Optional[str] = None,
        index_endpoint_id: Optional[str] = None,
        deployed_index_id: str = "document_embeddings",
    ):
        """
        Initialize Vertex AI Vector Search client.

        Args:
            project_id: GCP project ID (defaults to env var GCP_PROJECT_ID)
            location: GCP region (e.g., "us-central1")
            index_id: Matching Engine Index ID
            index_endpoint_id: Matching Engine Index Endpoint ID
            deployed_index_id: ID of deployed index
        """
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        if not self.project_id:
            raise ValueError("GCP_PROJECT_ID must be set")

        # Get index and endpoint IDs first (needed for location extraction)
        self.index_id = index_id or os.getenv("VERTEX_INDEX_ID")
        self.index_endpoint_id = index_endpoint_id or os.getenv("VERTEX_INDEX_ENDPOINT_ID")

        self.location = location
        self.deployed_index_id = deployed_index_id

        # Extract location from index ID to prevent mismatch
        if self.index_id:
            parts = self.index_id.split('/')
            if len(parts) >= 4 and parts[2] == 'locations':
                self.location = parts[3]
                logger.info(f"Detected location from index ID: {self.location}")

        # Initialize Vertex AI
        aiplatform.init(project=self.project_id, location=self.location)

        if not self.index_id or not self.index_endpoint_id:
            raise ValueError("VERTEX_INDEX_ID and VERTEX_INDEX_ENDPOINT_ID must be set")

        self.index = MatchingEngineIndex(index_name=self.index_id)
        self.index_endpoint = MatchingEngineIndexEndpoint(
            index_endpoint_name=self.index_endpoint_id
        )

        logger.info(
            "VertexVectorSearch initialized",
            extra={
                "project_id": self.project_id,
                "location": location,
                "index_id": self.index_id,
                "endpoint_id": self.index_endpoint_id,
            },
        )

    async def upsert_vectors(
        self,
        vectors: list[dict[str, Any]],
        batch_size: int = 100,
    ) -> None:
        """
        Upsert vectors to Vertex AI index.

        Args:
            vectors: List of vector dictionaries with keys:
                - id: Unique vector ID
                - embedding: List of floats (384 dims for all-MiniLM-L6-v2)
                - metadata: Dict with account_id, privacy_level, etc.
            batch_size: Batch size for upsert operations

        Note:
            Vertex AI uses "streaming updates" - vectors are indexed asynchronously.
            Updates typically take 1-5 minutes to be searchable.
        """
        if not vectors:
            logger.warning("No vectors to upsert")
            return

        logger.info(f"Upserting {len(vectors)} vectors to Vertex AI")

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._sync_upsert, vectors, batch_size)

    def _sync_upsert(self, vectors: list[dict[str, Any]], batch_size: int) -> None:
        # Convert to Vertex AI format
        datapoints = []
        for v in vectors:
            # Create restricts for privacy-aware filtering
            restricts = []

            metadata = v.get("metadata", {})
            account_id = metadata.get("account_id")
            privacy_level = metadata.get("privacy_level", "PUBLIC")

            if account_id:
                restricts.append({
                    "namespace": "account_id",
                    "allow_list": [account_id]
                })

            restricts.append({
                "namespace": "privacy_level",
                "allow_list": [privacy_level]
            })

            datapoint = {
                "datapoint_id": v["id"],
                "feature_vector": v["embedding"],
                "restricts": restricts,
            }
            datapoints.append(datapoint)

        # Batch upsert
        for i in range(0, len(datapoints), batch_size):
            batch = datapoints[i:i + batch_size]

            try:
                # Upsert batch using streaming update
                self.index.upsert_datapoints(datapoints=batch)

                logger.info(
                    f"Upserted batch {i // batch_size + 1}",
                    extra={
                        "batch_size": len(batch),
                        "total_batches": (len(datapoints) + batch_size - 1) // batch_size,
                    },
                )

            except Exception as e:
                logger.error(
                    f"Failed to upsert batch {i // batch_size + 1}",
                    extra={"error": str(e)},
                    exc_info=True,
                )
                raise

        logger.info(
            "All vectors upserted successfully",
            extra={"total_vectors": len(vectors)},
        )

    async def search(
        self,
        query_embedding: list[float],
        account_id: str,
        top_k: int = 5,
        privacy_level: Optional[str] = None,
        retry_delay: int = 30,
        max_retries: int = 3,
    ) -> list[dict[str, Any]]:
        """
        Search for similar vectors with privacy filtering.

        SECURITY: account_id is REQUIRED to prevent cross-account data leaks.
        All searches are scoped to a single account.

        Args:
            query_embedding: Query vector (384 dims)
            account_id: REQUIRED - Account ID to scope search (prevents data leaks)
            top_k: Number of results to return
            privacy_level: Optional privacy level filter
            retry_delay: Seconds to wait between retries
            max_retries: Maximum number of retries

        Returns:
            List of search results with keys:
                - id: Vector ID
                - score: Similarity score (0-1)
                - metadata: Vector metadata

        Raises:
            ValueError: If account_id is empty or invalid
        """
        # SECURITY: Validate account_id is provided
        if not account_id or not account_id.strip():
            raise ValueError("account_id is required for vector search (security: prevents cross-account data leaks)")
        for attempt in range(max_retries):
            try:
                results = await self._perform_search(query_embedding, top_k, account_id, privacy_level)
                if results:
                    return results
                if attempt < max_retries - 1:
                    logger.warning(f"No results yet, retrying in {retry_delay}s (attempt {attempt+1}/{max_retries})")
                    await asyncio.sleep(retry_delay)
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                await asyncio.sleep(retry_delay)
        return []

    async def _perform_search(
        self,
        query_embedding: list[float],
        top_k: int,
        account_id: str,
        privacy_level: Optional[str],
    ) -> list[dict[str, Any]]:
        # Build restricts for privacy-aware search
        # SECURITY: account_id filter is ALWAYS applied (required parameter)
        restricts = [
            {
                "namespace": "account_id",
                "allow_list": [account_id]
            }
        ]

        if privacy_level:
            restricts.append({
                "namespace": "privacy_level",
                "allow_list": [privacy_level]
            })

        try:
            # Query index endpoint
            # SECURITY: restricts always includes account_id filter (required)
            loop = asyncio.get_event_loop()

            # Use functools.partial to properly pass keyword arguments to find_neighbors
            from functools import partial
            find_neighbors_with_filter = partial(
                self.index_endpoint.find_neighbors,
                deployed_index_id=self.deployed_index_id,
                queries=[query_embedding],
                num_neighbors=top_k,
                filter=restricts  # Always has at least account_id filter
            )
            response = await loop.run_in_executor(None, find_neighbors_with_filter)

            # Parse results
            results = []
            for neighbor_list in response:
                for neighbor in neighbor_list:
                    results.append({
                        "id": neighbor.id,
                        "score": neighbor.distance,  # Normalized similarity score
                        "metadata": {},  # Vertex AI doesn't return metadata in search
                    })

            logger.info(
                "Vector search completed",
                extra={
                    "top_k": top_k,
                    "results_found": len(results),
                    "account_id": account_id,
                    "privacy_level": privacy_level,
                },
            )

            return results

        except Exception as e:
            logger.error(
                "Vector search failed",
                extra={
                    "error": str(e),
                    "top_k": top_k,
                    "account_id": account_id,
                },
                exc_info=True,
            )
            raise

    async def delete_vectors(self, vector_ids: list[str]) -> None:
        """
        Delete vectors from index.

        Args:
            vector_ids: List of vector IDs to delete
        """
        if not vector_ids:
            return

        try:
            self.index.remove_datapoints(datapoint_ids=vector_ids)

            logger.info(
                "Vectors deleted",
                extra={"count": len(vector_ids)},
            )

        except Exception as e:
            logger.error(
                "Failed to delete vectors",
                extra={"error": str(e), "count": len(vector_ids)},
                exc_info=True,
            )
            raise

    async def get_index_stats(self) -> dict[str, Any]:
        """
        Get index statistics.

        Returns:
            Dict with index stats (vector count, dimensions, etc.)
        """
        try:
            # Refresh index to get latest stats
            self.index = self.index.get()

            stats = {
                "index_id": self.index_id,
                "display_name": self.index.display_name,
                "deployed_indexes": len(self.index_endpoint.deployed_indexes) if self.index_endpoint else 0,
                "description": self.index.description or "",
            }

            return stats

        except Exception as e:
            logger.error(f"Failed to get index stats: {e}")
            return {}

    async def create_collection(self, collection_name: str) -> None:
        """
        Create collection (not applicable for Vertex AI).

        Vertex AI uses a single index. This is a no-op for compatibility.
        """
        logger.info(f"Collection creation not applicable for Vertex AI: {collection_name}")

    async def collection_exists(self, collection_name: str) -> bool:
        """
        Check if collection exists (always True for Vertex AI).

        Args:
            collection_name: Collection name

        Returns:
            Always True for compatibility
        """
        return True

    def close(self):
        """Close client (no-op for Vertex AI)."""
        logger.info("VertexVectorSearch closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


class VertexVectorSearchFactory:
    """
    Factory for creating VertexVectorSearch instances.

    Useful for testing and dependency injection.
    """

    @staticmethod
    def create(
        project_id: Optional[str] = None,
        location: str = "us-central1",
        index_id: Optional[str] = None,
        index_endpoint_id: Optional[str] = None,
    ) -> VertexVectorSearch:
        """
        Create VertexVectorSearch instance.

        Args:
            project_id: GCP project ID
            location: GCP region
            index_id: Index ID
            index_endpoint_id: Index endpoint ID

        Returns:
            VertexVectorSearch instance
        """
        return VertexVectorSearch(
            project_id=project_id,
            location=location,
            index_id=index_id,
            index_endpoint_id=index_endpoint_id,
        )
