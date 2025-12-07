"""Unit tests for Qdrant vector store adapter (embedder version)."""
import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch
from qdrant_client.http.exceptions import UnexpectedResponse

from embedder.adapters.qdrant_vector_store import QdrantVectorStore
from embedder.domain.models import TextChunk, EmbeddedChunk
from embedder.ports.vector_store import VectorStoreError


class TestQdrantVectorStore:
    """Test suite for QdrantVectorStore adapter."""

    @pytest.fixture
    def mock_qdrant_client(self):
        """Create mock Qdrant client."""
        with patch("embedder.adapters.qdrant_vector_store.QdrantClient") as mock:
            yield mock

    @pytest.fixture
    def vector_store(self, mock_qdrant_client):
        """Create QdrantVectorStore with mocked client."""
        return QdrantVectorStore(url="http://localhost:6333")

    @pytest.fixture
    def sample_text_chunk(self):
        """Create sample text chunk."""
        return TextChunk(
            item_id="test-item-1",
            chunk_id=0,
            text="This is test content for embedding",
            kind="page",
            path="/test/page",
            version=1,
            ts=datetime(2025, 10, 19, 12, 0, 0),
            title="Test Page",
            lang="en",
        )

    @pytest.fixture
    def sample_embedded_chunk(self, sample_text_chunk):
        """Create sample embedded chunk."""
        return EmbeddedChunk(
            chunk=sample_text_chunk, vector=[0.1, 0.2, 0.3, 0.4]
        )

    def test_init_success(self, mock_qdrant_client):
        """Test successful initialization."""
        # Act
        store = QdrantVectorStore(url="http://test:6333")

        # Assert
        mock_qdrant_client.assert_called_once_with(url="http://test:6333")

    def test_init_connection_failure_raises_error(self, mock_qdrant_client):
        """Test initialization failure raises VectorStoreError."""
        # Arrange
        mock_qdrant_client.side_effect = Exception("Connection refused")

        # Act & Assert
        with pytest.raises(VectorStoreError, match="Failed to connect"):
            QdrantVectorStore(url="http://invalid:6333")

    def test_initialize_collection_success(self, vector_store):
        """Test successful collection initialization."""
        # Act
        vector_store.initialize_collection(
            collection_name="test_collection", vector_dimension=384
        )

        # Assert
        vector_store._client.recreate_collection.assert_called_once()
        call_args = vector_store._client.recreate_collection.call_args
        assert call_args[1]["collection_name"] == "test_collection"
        assert call_args[1]["vectors_config"].size == 384

    def test_initialize_collection_recreates_existing(self, vector_store):
        """Test collection initialization recreates existing collection."""
        # Arrange - simulate existing collection
        vector_store._client.collection_exists = Mock(return_value=True)

        # Act
        vector_store.initialize_collection("existing_collection", 384)

        # Assert - should call recreate (which deletes if exists)
        vector_store._client.recreate_collection.assert_called_once()

    def test_initialize_collection_failure_raises_error(self, vector_store):
        """Test collection initialization failure raises VectorStoreError."""
        # Arrange
        vector_store._client.recreate_collection.side_effect = UnexpectedResponse(
            status_code=500, reason_phrase="Internal error", content=b""
        )

        # Act & Assert
        with pytest.raises(VectorStoreError, match="Failed to initialize collection"):
            vector_store.initialize_collection("test_collection", 384)

    def test_upsert_chunks_single_chunk(self, vector_store, sample_embedded_chunk):
        """Test upserting a single chunk."""
        # Act
        vector_store.upsert_chunks("test_collection", [sample_embedded_chunk])

        # Assert
        vector_store._client.upsert.assert_called_once()
        call_args = vector_store._client.upsert.call_args
        assert call_args[1]["collection_name"] == "test_collection"
        points = call_args[1]["points"]
        assert len(points) == 1
        assert points[0].id == "test-item-1:0"
        assert points[0].vector == [0.1, 0.2, 0.3, 0.4]

    def test_upsert_chunks_multiple_chunks(self, vector_store):
        """Test upserting multiple chunks."""
        # Arrange
        chunks = [
            EmbeddedChunk(
                chunk=TextChunk(
                    item_id="item-1",
                    chunk_id=i,
                    text=f"Chunk {i}",
                    kind="page",
                    path="/test",
                    version=1,
                    ts=datetime.now(),
                ),
                vector=[float(i)] * 4,
            )
            for i in range(5)
        ]

        # Act
        vector_store.upsert_chunks("test_collection", chunks)

        # Assert
        call_args = vector_store._client.upsert.call_args
        points = call_args[1]["points"]
        assert len(points) == 5
        assert points[0].id == "item-1:0"
        assert points[4].id == "item-1:4"

    def test_upsert_chunks_empty_list(self, vector_store):
        """Test upserting empty list does nothing."""
        # Act
        vector_store.upsert_chunks("test_collection", [])

        # Assert - should not call upsert
        vector_store._client.upsert.assert_not_called()

    def test_upsert_chunks_includes_all_payload_fields(
        self, vector_store, sample_embedded_chunk
    ):
        """Test upsert includes all payload fields."""
        # Act
        vector_store.upsert_chunks("test_collection", [sample_embedded_chunk])

        # Assert
        call_args = vector_store._client.upsert.call_args
        payload = call_args[1]["points"][0].payload
        assert payload["item_id"] == "test-item-1"
        assert payload["chunk_id"] == 0
        assert payload["kind"] == "page"
        assert payload["path"] == "/test/page"
        assert payload["version"] == 1
        assert payload["text"] == "This is test content for embedding"
        assert payload["title"] == "Test Page"
        assert payload["lang"] == "en"
        assert "ts" in payload

    def test_upsert_chunks_omits_none_optional_fields(self, vector_store):
        """Test upsert omits optional fields that are None."""
        # Arrange
        chunk = EmbeddedChunk(
            chunk=TextChunk(
                item_id="test-1",
                chunk_id=0,
                text="Test",
                kind="page",
                path="/test",
                version=1,
                ts=datetime.now(),
                title=None,  # Optional field
                lang=None,  # Optional field
            ),
            vector=[0.1, 0.2],
        )

        # Act
        vector_store.upsert_chunks("test_collection", [chunk])

        # Assert
        call_args = vector_store._client.upsert.call_args
        payload = call_args[1]["points"][0].payload
        assert "title" not in payload
        assert "lang" not in payload

    def test_upsert_chunks_deterministic_point_id(self, vector_store):
        """Test point IDs are deterministic for idempotent upserts."""
        # Arrange
        chunk1 = EmbeddedChunk(
            chunk=TextChunk(
                item_id="item-123",
                chunk_id=5,
                text="Test",
                kind="page",
                path="/test",
                version=1,
                ts=datetime.now(),
            ),
            vector=[0.1],
        )

        chunk2 = EmbeddedChunk(
            chunk=TextChunk(
                item_id="item-123",
                chunk_id=5,
                text="Different text",  # Same item_id and chunk_id
                kind="page",
                path="/test",
                version=2,
                ts=datetime.now(),
            ),
            vector=[0.2],
        )

        # Act
        vector_store.upsert_chunks("coll", [chunk1])
        call1 = vector_store._client.upsert.call_args[1]["points"][0].id

        vector_store.upsert_chunks("coll", [chunk2])
        call2 = vector_store._client.upsert.call_args[1]["points"][0].id

        # Assert - same ID for idempotent upsert
        assert call1 == "item-123:5"
        assert call2 == "item-123:5"

    def test_upsert_chunks_failure_raises_error(self, vector_store, sample_embedded_chunk):
        """Test upsert failure raises VectorStoreError."""
        # Arrange
        vector_store._client.upsert.side_effect = UnexpectedResponse(
            status_code=500, reason_phrase="Server error", content=b""
        )

        # Act & Assert
        with pytest.raises(VectorStoreError, match="Failed to upsert chunks"):
            vector_store.upsert_chunks("test_collection", [sample_embedded_chunk])

    def test_delete_chunks_by_item_success(self, vector_store):
        """Test successful deletion by item_id."""
        # Act
        vector_store.delete_chunks_by_item("test_collection", "item-123")

        # Assert
        vector_store._client.delete.assert_called_once()
        call_args = vector_store._client.delete.call_args
        assert call_args[1]["collection_name"] == "test_collection"
        # Verify filter matches item_id
        filter_selector = call_args[1]["points_selector"]
        assert filter_selector is not None

    def test_delete_chunks_by_item_failure_raises_error(self, vector_store):
        """Test deletion failure raises VectorStoreError."""
        # Arrange
        vector_store._client.delete.side_effect = UnexpectedResponse(
            status_code=404, reason_phrase="Not found", content=b""
        )

        # Act & Assert
        with pytest.raises(VectorStoreError, match="Failed to delete chunks"):
            vector_store.delete_chunks_by_item("test_collection", "item-123")

    def test_close_success(self, vector_store):
        """Test successful client close."""
        # Act
        vector_store.close()

        # Assert
        vector_store._client.close.assert_called_once()

    def test_close_handles_exceptions_gracefully(self, vector_store):
        """Test close handles exceptions without raising."""
        # Arrange
        vector_store._client.close.side_effect = Exception("Close error")

        # Act - should not raise
        vector_store.close()

        # Assert
        vector_store._client.close.assert_called_once()

    def test_upsert_chunks_with_special_characters_in_text(self, vector_store):
        """Test upserting chunks with special characters."""
        # Arrange
        chunk = EmbeddedChunk(
            chunk=TextChunk(
                item_id="test-1",
                chunk_id=0,
                text="Special chars: <script>alert('xss')</script> & \" ' \n\t",
                kind="page",
                path="/test",
                version=1,
                ts=datetime.now(),
            ),
            vector=[0.1],
        )

        # Act
        vector_store.upsert_chunks("coll", [chunk])

        # Assert - should handle special characters
        call_args = vector_store._client.upsert.call_args
        payload = call_args[1]["points"][0].payload
        assert "<script>" in payload["text"]

    def test_upsert_chunks_with_unicode_in_metadata(self, vector_store):
        """Test upserting chunks with Unicode in metadata."""
        # Arrange
        chunk = EmbeddedChunk(
            chunk=TextChunk(
                item_id="测试-123",
                chunk_id=0,
                text="Test",
                kind="page",
                path="/测试/路径",
                version=1,
                ts=datetime.now(),
                title="测试标题 🚀",
                lang="zh",
            ),
            vector=[0.1],
        )

        # Act
        vector_store.upsert_chunks("coll", [chunk])

        # Assert
        call_args = vector_store._client.upsert.call_args
        payload = call_args[1]["points"][0].payload
        assert payload["title"] == "测试标题 🚀"
        assert payload["path"] == "/测试/路径"

    def test_upsert_chunks_large_batch(self, vector_store):
        """Test upserting large batch of chunks (boundary test)."""
        # Arrange - simulate large batch
        chunks = [
            EmbeddedChunk(
                chunk=TextChunk(
                    item_id=f"item-{i}",
                    chunk_id=0,
                    text=f"Chunk {i}",
                    kind="page",
                    path=f"/item/{i}",
                    version=1,
                    ts=datetime.now(),
                ),
                vector=[float(i % 100)] * 384,
            )
            for i in range(1000)
        ]

        # Act
        vector_store.upsert_chunks("test_collection", chunks)

        # Assert
        call_args = vector_store._client.upsert.call_args
        points = call_args[1]["points"]
        assert len(points) == 1000

    def test_delete_chunks_by_item_with_special_characters(self, vector_store):
        """Test deletion with special characters in item_id."""
        # Act
        vector_store.delete_chunks_by_item("coll", "item-with-'quotes'-and-&-chars")

        # Assert - should handle special characters
        vector_store._client.delete.assert_called_once()

    def test_upsert_chunks_vector_dimension_mismatch(self, vector_store):
        """Test upserting chunks with inconsistent vector dimensions (implicit test)."""
        # Arrange
        chunks = [
            EmbeddedChunk(
                chunk=TextChunk(
                    item_id="item-1",
                    chunk_id=0,
                    text="Test",
                    kind="page",
                    path="/test",
                    version=1,
                    ts=datetime.now(),
                ),
                vector=[0.1] * 384,  # 384 dimensions
            ),
            EmbeddedChunk(
                chunk=TextChunk(
                    item_id="item-2",
                    chunk_id=0,
                    text="Test",
                    kind="page",
                    path="/test",
                    version=1,
                    ts=datetime.now(),
                ),
                vector=[0.1] * 768,  # 768 dimensions - mismatch!
            ),
        ]

        # Act - Qdrant should reject this
        # We're testing that our adapter passes through the data
        vector_store.upsert_chunks("coll", chunks)

        # Assert - verify we passed the data (Qdrant will reject it)
        call_args = vector_store._client.upsert.call_args
        points = call_args[1]["points"]
        assert len(points[0].vector) == 384
        assert len(points[1].vector) == 768
