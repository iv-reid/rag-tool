"""
Unit tests for VertexVectorSearch adapter.

Tests Vertex AI Vector Search functionality with mocked clients.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock

from libs.gcp_adapters.vertex_vector_search import VertexVectorSearch, VertexVectorSearchFactory


class TestVertexVectorSearch:
    """Test VertexVectorSearch adapter."""

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    def test_initialization(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
        mock_gcp_region,
    ):
        """Test VertexVectorSearch initialization."""
        index_id = "projects/test/indexes/test-index"
        endpoint_id = "projects/test/indexEndpoints/test-endpoint"

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            location=mock_gcp_region,
            index_id=index_id,
            index_endpoint_id=endpoint_id,
        )

        assert search.project_id == mock_gcp_project_id
        assert search.location == mock_gcp_region
        assert search.index_id == index_id
        assert search.index_endpoint_id == endpoint_id

        mock_ai_init.assert_called_once_with(
            project=mock_gcp_project_id, location=mock_gcp_region
        )

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_upsert_vectors(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
        sample_vector_data,
    ):
        """Test upserting vectors."""
        mock_index = Mock()
        mock_index.upsert_datapoints = Mock()
        mock_index_class.return_value = mock_index

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        await search.upsert_vectors(sample_vector_data)

        # Verify upsert was called
        mock_index.upsert_datapoints.assert_called_once()

        # Verify datapoints format
        call_args = mock_index.upsert_datapoints.call_args
        datapoints = call_args[1]["datapoints"]

        assert len(datapoints) == 2
        assert datapoints[0]["datapoint_id"] == "vec-1"
        assert len(datapoints[0]["feature_vector"]) == 384
        assert "restricts" in datapoints[0]

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_upsert_vectors_with_privacy_filtering(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
        sample_vector_data,
    ):
        """Test that privacy metadata is included as restricts."""
        mock_index = Mock()
        mock_index.upsert_datapoints = Mock()
        mock_index_class.return_value = mock_index

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        await search.upsert_vectors(sample_vector_data)

        call_args = mock_index.upsert_datapoints.call_args
        datapoints = call_args[1]["datapoints"]

        # Check first vector's restricts
        vec1_restricts = datapoints[0]["restricts"]
        account_restrict = next(r for r in vec1_restricts if r["namespace"] == "account_id")
        privacy_restrict = next(
            r for r in vec1_restricts if r["namespace"] == "privacy_level"
        )

        assert account_restrict["allow_list"] == ["acc-123"]
        assert privacy_restrict["allow_list"] == ["INTERNAL"]

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_upsert_empty_vectors(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
    ):
        """Test upserting empty vector list (should be no-op)."""
        mock_index = Mock()
        mock_index.upsert_datapoints = Mock()
        mock_index_class.return_value = mock_index

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        await search.upsert_vectors([])

        # Should not call upsert
        mock_index.upsert_datapoints.assert_not_called()

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_search_vectors(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
        sample_query_embedding,
    ):
        """Test searching for similar vectors."""
        # Mock search results
        neighbor1 = Mock()
        neighbor1.id = "vec-1"
        neighbor1.distance = 0.95

        neighbor2 = Mock()
        neighbor2.id = "vec-2"
        neighbor2.distance = 0.88

        mock_endpoint = Mock()
        mock_endpoint.find_neighbors = Mock(return_value=[[neighbor1, neighbor2]])
        mock_endpoint_class.return_value = mock_endpoint

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        results = await search.search(sample_query_embedding, account_id="acc-123", top_k=5)

        # Verify results
        assert len(results) == 2
        assert results[0]["id"] == "vec-1"
        assert results[0]["score"] == 0.95
        assert results[1]["id"] == "vec-2"
        assert results[1]["score"] == 0.88

        # Verify find_neighbors was called
        mock_endpoint.find_neighbors.assert_called_once()

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_search_with_privacy_filter(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
        sample_query_embedding,
    ):
        """Test search with account_id and privacy_level filtering."""
        mock_endpoint = Mock()
        mock_endpoint.find_neighbors = Mock(return_value=[[]])
        mock_endpoint_class.return_value = mock_endpoint

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        await search.search(
            sample_query_embedding,
            account_id="acc-123",
            top_k=5,
            privacy_level="INTERNAL",
        )

        # Verify filtering was applied
        call_args = mock_endpoint.find_neighbors.call_args
        filter_restricts = call_args[1]["filter"]

        assert len(filter_restricts) == 2

        # Check account_id filter
        account_filter = next(
            f for f in filter_restricts if f["namespace"] == "account_id"
        )
        assert account_filter["allow_list"] == ["acc-123"]

        # Check privacy_level filter
        privacy_filter = next(
            f for f in filter_restricts if f["namespace"] == "privacy_level"
        )
        assert privacy_filter["allow_list"] == ["INTERNAL"]

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_delete_vectors(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
    ):
        """Test deleting vectors."""
        mock_index = Mock()
        mock_index.remove_datapoints = Mock()
        mock_index_class.return_value = mock_index

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        vector_ids = ["vec-1", "vec-2", "vec-3"]
        await search.delete_vectors(vector_ids)

        # Verify deletion
        mock_index.remove_datapoints.assert_called_once_with(datapoint_ids=vector_ids)

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_delete_empty_list(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
    ):
        """Test deleting empty list (should be no-op)."""
        mock_index = Mock()
        mock_index.remove_datapoints = Mock()
        mock_index_class.return_value = mock_index

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        await search.delete_vectors([])

        # Should not call remove
        mock_index.remove_datapoints.assert_not_called()

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_get_index_stats(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
    ):
        """Test getting index statistics."""
        mock_index = Mock()
        mock_index.display_name = "Test Index"
        mock_index.description = "Test description"
        mock_index.get = Mock(return_value=mock_index)
        mock_index_class.return_value = mock_index

        mock_endpoint = Mock()
        mock_endpoint.deployed_indexes = [Mock(), Mock()]  # 2 deployed indexes
        mock_endpoint_class.return_value = mock_endpoint

        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        stats = await search.get_index_stats()

        assert stats["display_name"] == "Test Index"
        assert stats["description"] == "Test description"
        assert stats["deployed_indexes"] == 2

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    async def test_collection_exists(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
    ):
        """Test collection_exists (always returns True for Vertex AI)."""
        search = VertexVectorSearch(
            project_id=mock_gcp_project_id,
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        exists = await search.collection_exists("any-collection")

        # Always True for Vertex AI (compatibility method)
        assert exists is True

    def test_initialization_without_index_ids(self, mock_gcp_project_id, monkeypatch):
        """Test initialization fails without index IDs."""
        monkeypatch.delenv("VERTEX_INDEX_ID", raising=False)
        monkeypatch.delenv("VERTEX_INDEX_ENDPOINT_ID", raising=False)

        with pytest.raises(
            ValueError,
            match="VERTEX_INDEX_ID and VERTEX_INDEX_ENDPOINT_ID must be set",
        ):
            VertexVectorSearch(
                project_id=mock_gcp_project_id,
                index_id=None,
                index_endpoint_id=None,
            )


class TestVertexVectorSearchFactory:
    """Test VertexVectorSearchFactory."""

    @patch("libs.gcp_adapters.vertex_vector_search.aiplatform.init")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndex")
    @patch("libs.gcp_adapters.vertex_vector_search.MatchingEngineIndexEndpoint")
    def test_create(
        self,
        mock_endpoint_class,
        mock_index_class,
        mock_ai_init,
        mock_gcp_project_id,
    ):
        """Test factory create method."""
        search = VertexVectorSearchFactory.create(
            project_id=mock_gcp_project_id,
            location="us-central1",
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

        assert isinstance(search, VertexVectorSearch)
        assert search.project_id == mock_gcp_project_id
        assert search.location == "us-central1"
