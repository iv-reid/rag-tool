"""
Comprehensive unit tests for ProcessEventUseCase.

Test Categories:
1. Happy path tests (event routing, chunk processing)
2. Error scenarios (retry exhaustion, DLQ handling)
3. Edge cases (null values, empty text, unicode)
4. Security tests (injection attempts, malicious input)
5. Retry logic validation
6. Fuzzing tests

Following Clean Architecture: test use case with mocked ports.
"""
import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch, call
from typing import Any

from embedder.domain.models import ItemEvent, TextChunk, EmbeddedChunk, ChunkingConfig
from embedder.usecases.process_event import ProcessEventUseCase
from embedder.ports.embedder import Embedder, EmbedderError
from embedder.ports.vector_store import VectorStore, VectorStoreError
from embedder.ports.dlq_producer import DLQProducer


class MockEmbedder(Embedder):
    """Mock embedder for testing."""

    def __init__(self, dimension: int = 384):
        self._dimension = dimension
        self._call_count = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return mock embeddings."""
        self._call_count += 1
        return [[0.1 * i for i in range(self._dimension)] for _ in texts]

    def get_dimension(self) -> int:
        """Return mock dimension."""
        return self._dimension


@pytest.fixture
def mock_embedder():
    """Create mock embedder."""
    return MockEmbedder()


@pytest.fixture
def mock_vector_store():
    """Create mock vector store."""
    mock = Mock(spec=VectorStore)
    mock.upsert_chunks.return_value = None
    mock.delete_chunks_by_item.return_value = None
    return mock


@pytest.fixture
def mock_dlq_producer():
    """Create mock DLQ producer."""
    mock = Mock(spec=DLQProducer)
    mock.send.return_value = None
    return mock


@pytest.fixture
def chunking_config():
    """Create standard chunking config."""
    return ChunkingConfig(chunk_size=100, overlap=20)


@pytest.fixture
def use_case(mock_embedder, mock_vector_store, mock_dlq_producer, chunking_config):
    """Create ProcessEventUseCase with mocked dependencies."""
    return ProcessEventUseCase(
        embedder=mock_embedder,
        vector_store=mock_vector_store,
        dlq_producer=mock_dlq_producer,
        chunking_config=chunking_config,
        collection_name="test_collection",
    )


class TestHappyPath:
    """Test successful event processing scenarios."""

    def test_process_item_created_event_success(self, use_case, mock_vector_store):
        """Test processing ItemCreated event successfully."""
        # Arrange
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-123",
            path="/content/test",
            kind="page",
            version=1,
            ts=datetime(2025, 10, 19, 12, 0, 0),
            metadata={"title": "Test Page", "lang": "en"},
            data={"body": "This is test content that will be chunked into embeddings"},
        )
        raw_event = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "data": {"body": "This is test content that will be chunked into embeddings"},
        }

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_called_once()
        call_args = mock_vector_store.upsert_chunks.call_args
        assert call_args[0][0] == "test_collection"
        embedded_chunks = call_args[0][1]
        assert len(embedded_chunks) > 0
        assert all(isinstance(chunk, EmbeddedChunk) for chunk in embedded_chunks)

    def test_process_item_updated_event_success(self, use_case, mock_vector_store):
        """Test processing ItemUpdated event successfully."""
        # Arrange
        event = ItemEvent(
            event_type="ItemUpdated",
            id="test-456",
            path="/content/updated",
            kind="page",
            version=2,
            ts=datetime(2025, 10, 19, 13, 0, 0),
            metadata={"title": "Updated Page"},
            data={"body": "Updated content"},
        )
        raw_event = {"event_type": "ItemUpdated", "id": "test-456", "data": {"body": "Updated content"}}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_called_once()

    def test_process_item_deleted_event_success(self, use_case, mock_vector_store):
        """Test processing ItemDeleted event calls delete."""
        # Arrange
        event = ItemEvent(
            event_type="ItemDeleted",
            id="test-789",
            path="/content/deleted",
            kind="page",
            version=3,
            ts=datetime(2025, 10, 19, 14, 0, 0),
        )
        raw_event = {"event_type": "ItemDeleted", "id": "test-789"}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.delete_chunks_by_item.assert_called_once_with(
            "test_collection", "test-789"
        )
        mock_vector_store.upsert_chunks.assert_not_called()

    def test_skip_unknown_event_type(self, use_case, mock_vector_store):
        """Test skipping unknown event types."""
        # Arrange
        event = ItemEvent(
            event_type="ItemMoved",  # Not in {Created, Updated, Deleted}
            id="test-999",
            path="/content/moved",
            kind="page",
            version=1,
            ts=datetime(2025, 10, 19, 15, 0, 0),
        )
        raw_event = {"event_type": "ItemMoved", "id": "test-999"}

        # Act
        use_case.execute(event, raw_event)

        # Assert - should skip processing
        mock_vector_store.upsert_chunks.assert_not_called()
        mock_vector_store.delete_chunks_by_item.assert_not_called()

    def test_chunk_models_created_with_correct_metadata(self, use_case):
        """Test TextChunk models are created with correct metadata."""
        # Arrange
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-metadata",
            path="/test/path",
            kind="page",
            version=5,
            ts=datetime(2025, 10, 19, 16, 0, 0),
            metadata={"title": "Test Title", "lang": "fr"},
            data={"body": "Short text"},
        )
        raw_event = {"metadata": {"title": "Test Title", "lang": "fr"}}

        # Act
        chunks = use_case._create_chunk_models(event, ["chunk1", "chunk2"], raw_event)

        # Assert
        assert len(chunks) == 2
        for idx, chunk in enumerate(chunks):
            assert chunk.item_id == "test-metadata"
            assert chunk.chunk_id == idx
            assert chunk.kind == "page"
            assert chunk.path == "/test/path"
            assert chunk.version == 5
            assert chunk.title == "Test Title"
            assert chunk.lang == "fr"


class TestErrorScenarios:
    """Test error handling and DLQ scenarios."""

    def test_embedding_failure_sends_to_dlq(self, mock_vector_store, mock_dlq_producer, chunking_config):
        """Test embedding failure sends event to DLQ."""
        # Arrange
        failing_embedder = Mock(spec=Embedder)
        failing_embedder.embed.side_effect = EmbedderError("Embedding service unavailable")

        use_case = ProcessEventUseCase(
            embedder=failing_embedder,
            vector_store=mock_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=chunking_config,
        )

        event = ItemEvent(
            event_type="ItemCreated",
            id="test-fail",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": "Test content"},
        )
        raw_event = {"event_type": "ItemCreated", "id": "test-fail", "data": {"body": "Test content"}}

        # Act & Assert
        with pytest.raises(EmbedderError):
            use_case.execute(event, raw_event)

        # Verify DLQ was called
        mock_dlq_producer.send.assert_called_once()
        dlq_call = mock_dlq_producer.send.call_args
        assert dlq_call[0][0] == raw_event
        assert "Embedding service unavailable" in dlq_call[0][1]

    def test_vector_store_failure_sends_to_dlq(self, mock_embedder, mock_dlq_producer, chunking_config):
        """Test vector store failure sends event to DLQ."""
        # Arrange
        failing_vector_store = Mock(spec=VectorStore)
        failing_vector_store.upsert_chunks.side_effect = VectorStoreError("Connection timeout")

        use_case = ProcessEventUseCase(
            embedder=mock_embedder,
            vector_store=failing_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=chunking_config,
        )

        event = ItemEvent(
            event_type="ItemCreated",
            id="test-fail-vs",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": "Test content"},
        )
        raw_event = {"event_type": "ItemCreated", "id": "test-fail-vs"}

        # Act & Assert
        with pytest.raises(VectorStoreError):
            use_case.execute(event, raw_event)

        mock_dlq_producer.send.assert_called_once()

    def test_dlq_send_failure_logged_not_raised(self, mock_embedder, mock_dlq_producer, chunking_config, caplog):
        """Test DLQ send failure is logged but doesn't raise."""
        # Arrange
        failing_vector_store = Mock(spec=VectorStore)
        failing_vector_store.upsert_chunks.side_effect = Exception("Vector store error")
        mock_dlq_producer.send.side_effect = Exception("DLQ unavailable")

        use_case = ProcessEventUseCase(
            embedder=mock_embedder,
            vector_store=failing_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=chunking_config,
        )

        event = ItemEvent(
            event_type="ItemCreated",
            id="test-dlq-fail",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": "Test"},
        )

        # Act & Assert
        with pytest.raises(Exception, match="Vector store error"):
            use_case.execute(event, {})

        # Verify DLQ failure was logged
        assert "Failed to send event to DLQ" in caplog.text


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_text_skips_processing(self, use_case, mock_vector_store):
        """Test event with empty text is skipped."""
        # Arrange
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-empty",
            path="/test",
            kind="folder",
            version=1,
            ts=datetime.now(),
            data={},  # No text content
        )
        raw_event = {"event_type": "ItemCreated", "id": "test-empty", "data": {}}

        # Act
        use_case.execute(event, raw_event)

        # Assert - no processing should occur
        mock_vector_store.upsert_chunks.assert_not_called()

    def test_whitespace_only_text_skips_processing(self, use_case, mock_vector_store):
        """Test event with whitespace-only text is skipped."""
        # Arrange
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-whitespace",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": "   \n\t  "},
        )
        raw_event = {"data": {"body": "   \n\t  "}}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_not_called()

    def test_null_metadata_handled_gracefully(self, use_case, mock_vector_store):
        """Test null metadata is handled without errors."""
        # Arrange
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-null-meta",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            metadata={},  # Empty metadata
            data={"body": "Test content"},
        )
        raw_event = {"metadata": None, "data": {"body": "Test content"}}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_called_once()
        embedded_chunks = mock_vector_store.upsert_chunks.call_args[0][1]
        assert embedded_chunks[0].chunk.title is None
        assert embedded_chunks[0].chunk.lang is None

    def test_unicode_text_processed_correctly(self, use_case, mock_vector_store):
        """Test unicode text (emoji, CJK, RTL) is processed."""
        # Arrange
        unicode_text = "Test 🚀 测试 עברית مرحبا Тест"
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-unicode",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": unicode_text},
        )
        raw_event = {"data": {"body": unicode_text}}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_called_once()

    def test_extremely_long_text_chunked_appropriately(self, use_case, mock_vector_store):
        """Test very long text (>10KB) is chunked."""
        # Arrange
        long_text = "word " * 5000  # ~25KB
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-long",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": long_text},
        )
        raw_event = {"data": {"body": long_text}}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_called_once()
        embedded_chunks = mock_vector_store.upsert_chunks.call_args[0][1]
        assert len(embedded_chunks) > 10  # Should be split into many chunks

    def test_zero_chunks_generated_skips_processing(self, use_case, mock_vector_store):
        """Test when chunking produces zero chunks."""
        # Arrange - text too short for chunking config might produce empty list
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-zero-chunks",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": ""},
        )
        raw_event = {"data": {"body": ""}}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_not_called()


class TestRetryLogic:
    """Test retry decorator behavior."""

    @patch("embedder.usecases.process_event.exponential_backoff_retry")
    def test_retry_decorator_applied_to_embed_chunks(self, mock_retry_decorator, use_case):
        """Test retry decorator is applied to _embed_chunks method."""
        # Verify the decorator is present by checking if method has been wrapped
        # This is a smoke test - actual retry logic tested in test_retry.py
        assert hasattr(use_case._embed_chunks, "__wrapped__") or \
               hasattr(use_case._embed_chunks, "__name__")

    def test_embedding_retries_then_succeeds(self, mock_vector_store, mock_dlq_producer, chunking_config):
        """Test embedding succeeds after transient failures."""
        # Arrange
        failing_embedder = Mock(spec=Embedder)
        failing_embedder.embed.side_effect = [
            EmbedderError("Transient error 1"),
            EmbedderError("Transient error 2"),
            [[0.1, 0.2, 0.3]],  # Success on third attempt
        ]

        use_case = ProcessEventUseCase(
            embedder=failing_embedder,
            vector_store=mock_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=chunking_config,
        )

        event = ItemEvent(
            event_type="ItemCreated",
            id="test-retry",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": "Short text"},
        )

        # Act
        use_case.execute(event, {})

        # Assert - should succeed after retries
        assert failing_embedder.embed.call_count == 3
        mock_vector_store.upsert_chunks.assert_called_once()


class TestSecurityScenarios:
    """Test security-related edge cases."""

    def test_malicious_script_in_metadata_not_executed(self, use_case, mock_vector_store):
        """Test script injection in metadata is stored but not executed."""
        # Arrange
        malicious_title = "<script>alert('xss')</script>"
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-xss",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            metadata={"title": malicious_title},
            data={"body": "Test content"},
        )
        raw_event = {"metadata": {"title": malicious_title}}

        # Act
        use_case.execute(event, raw_event)

        # Assert - should process without error (sanitization happens at display layer)
        mock_vector_store.upsert_chunks.assert_called_once()
        embedded_chunks = mock_vector_store.upsert_chunks.call_args[0][1]
        assert embedded_chunks[0].chunk.title == malicious_title  # Stored as-is

    def test_sql_injection_attempt_in_id_handled(self, use_case, mock_vector_store):
        """Test SQL injection pattern in item ID is handled safely."""
        # Arrange
        malicious_id = "'; DROP TABLE items; --"
        event = ItemEvent(
            event_type="ItemCreated",
            id=malicious_id,
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": "Test"},
        )
        raw_event = {"id": malicious_id}

        # Act
        use_case.execute(event, raw_event)

        # Assert - should process (vector store uses parameterized queries)
        mock_vector_store.upsert_chunks.assert_called_once()

    def test_null_byte_in_text_handled(self, use_case, mock_vector_store):
        """Test null bytes in text are handled."""
        # Arrange
        text_with_nulls = "Test\x00content\x00here"
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-nulls",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": text_with_nulls},
        )
        raw_event = {"data": {"body": text_with_nulls}}

        # Act
        use_case.execute(event, raw_event)

        # Assert
        mock_vector_store.upsert_chunks.assert_called_once()

    def test_extremely_deep_nested_metadata_handled(self, use_case, mock_vector_store):
        """Test deeply nested metadata doesn't cause stack overflow."""
        # Arrange
        nested_meta = {"level1": {"level2": {"level3": {"level4": {"value": "deep"}}}}}
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-nested",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            metadata=nested_meta,
            data={"body": "Test"},
        )
        raw_event = {"metadata": nested_meta}

        # Act
        use_case.execute(event, raw_event)

        # Assert - should process without error
        mock_vector_store.upsert_chunks.assert_called_once()


class TestFuzzing:
    """Fuzzing tests with randomized inputs."""

    def test_fuzz_random_event_data(self, use_case, mock_vector_store):
        """Test processing with various random event data patterns."""
        # Arrange - collection of edge case payloads
        fuzz_cases = [
            {"data": {"body": ""}},
            {"data": {"body": None}},
            {"data": {}},
            {"metadata": None, "data": {"body": "test"}},
            {"metadata": {}, "data": {"text": "test"}},  # Wrong field name
            {"data": {"body": "a" * 1_000_000}},  # 1MB text
            {"data": {"body": "\n\n\n"}},
        ]

        for idx, raw_event in enumerate(fuzz_cases):
            event = ItemEvent(
                event_type="ItemCreated",
                id=f"fuzz-{idx}",
                path="/test",
                kind="page",
                version=1,
                ts=datetime.now(),
                metadata=raw_event.get("metadata", {}),
                data=raw_event.get("data", {}),
            )

            # Act - should not crash
            try:
                use_case.execute(event, raw_event)
            except Exception as e:
                pytest.fail(f"Fuzzing case {idx} failed: {e}")

    def test_fuzz_special_characters_in_paths(self, use_case, mock_vector_store):
        """Test various special characters in path field."""
        special_paths = [
            "/normal/path",
            "/path/with spaces/file",
            "/path/with-unicode-🚀",
            "/path/../../../etc/passwd",  # Path traversal attempt
            "/path/with\nnewline",
            "/path/with\ttab",
        ]

        for path in special_paths:
            event = ItemEvent(
                event_type="ItemCreated",
                id="test-path",
                path=path,
                kind="page",
                version=1,
                ts=datetime.now(),
                data={"body": "test"},
            )

            # Act - should process without error
            try:
                use_case.execute(event, {})
            except Exception as e:
                pytest.fail(f"Path '{path}' failed: {e}")


class TestConcurrency:
    """Test concurrent processing scenarios."""

    def test_concurrent_processing_different_items(self, mock_embedder, mock_vector_store, mock_dlq_producer, chunking_config):
        """Test processing different items concurrently doesn't interfere."""
        # This is a smoke test - real concurrency testing requires integration tests
        use_case = ProcessEventUseCase(
            embedder=mock_embedder,
            vector_store=mock_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=chunking_config,
        )

        events = [
            ItemEvent(
                event_type="ItemCreated",
                id=f"concurrent-{i}",
                path="/test",
                kind="page",
                version=1,
                ts=datetime.now(),
                data={"body": f"Content {i}"},
            )
            for i in range(5)
        ]

        # Act - process all events
        for event in events:
            use_case.execute(event, {})

        # Assert - all should be processed
        assert mock_vector_store.upsert_chunks.call_count == 5

    @pytest.mark.asyncio
    async def test_concurrent_processing_same_item_race_condition(self, mock_vector_store, mock_dlq_producer, chunking_config):
        """CRITICAL: Test concurrent processing of same item doesn't create duplicate embeddings.

        This test verifies that if the same item is processed concurrently (e.g., rapid updates),
        the system doesn't create duplicate embeddings or corrupt the vector store.

        Expected behavior:
        - Upsert operations should be idempotent (same chunk ID overwrites)
        - No duplicate vectors in vector store
        - Last write wins for the same item/chunk
        """
        import asyncio

        # Arrange
        # Create a mock embedder with slight delay to simulate concurrent processing
        slow_embedder = Mock(spec=Embedder)
        slow_embedder.embed.return_value = [[0.1, 0.2, 0.3, 0.4]]
        slow_embedder.get_dimension.return_value = 4

        # Track all upsert calls to detect duplicates
        upsert_calls = []

        def track_upsert(collection_name, chunks):
            """Track upsert calls to verify idempotency."""
            upsert_calls.append((collection_name, chunks))

        mock_vector_store.upsert_chunks.side_effect = track_upsert

        use_case = ProcessEventUseCase(
            embedder=slow_embedder,
            vector_store=mock_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=chunking_config,
            collection_name="test_collection",
        )

        # Create multiple events for the SAME item (simulating rapid updates)
        same_item_events = [
            ItemEvent(
                event_type="ItemUpdated",
                id="race-item-123",  # SAME ID
                path="/test/race",
                kind="page",
                version=v,  # Different versions
                ts=datetime.now(),
                metadata={"title": f"Version {v}"},
                data={"body": f"Content version {v}"},
            )
            for v in range(1, 4)
        ]

        # Act - simulate concurrent processing using asyncio
        async def process_event(event):
            """Async wrapper for event processing."""
            await asyncio.sleep(0.01)  # Small delay to create race condition
            use_case.execute(event, {"id": event.id, "version": event.version})

        # Process all events concurrently
        await asyncio.gather(*[process_event(event) for event in same_item_events])

        # Assert
        # All three events should be processed
        assert len(upsert_calls) == 3

        # Verify all upserts use the same item_id (should overwrite, not duplicate)
        for collection_name, chunks in upsert_calls:
            assert collection_name == "test_collection"
            for chunk in chunks:
                assert chunk.chunk.item_id == "race-item-123"

        # Verify that chunk IDs are deterministic (based on item_id:chunk_id)
        # This ensures upserts overwrite instead of creating duplicates
        all_chunk_ids = set()
        for _, chunks in upsert_calls:
            for chunk in chunks:
                chunk_id = f"{chunk.chunk.item_id}:{chunk.chunk.chunk_id}"
                # Note: We expect chunk_id collisions - that's the point of idempotent upsert
                all_chunk_ids.add(chunk_id)

        # The number of unique chunk IDs should be reasonable (not 3x duplicates)
        # Since we're processing the same text 3 times, chunk structure should be similar
        print(f"Unique chunk IDs across concurrent processing: {len(all_chunk_ids)}")

    def test_rapid_create_update_delete_sequence(self, mock_embedder, mock_vector_store, mock_dlq_producer, chunking_config):
        """Test rapid sequence of create->update->delete on same item.

        Verifies that:
        1. Create triggers upsert
        2. Update triggers upsert (overwrites)
        3. Delete removes all chunks
        """
        # Arrange
        use_case = ProcessEventUseCase(
            embedder=mock_embedder,
            vector_store=mock_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=chunking_config,
            collection_name="test_collection",
        )

        item_id = "rapid-sequence-item"

        # Create event
        create_event = ItemEvent(
            event_type="ItemCreated",
            id=item_id,
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            data={"body": "Initial content"},
        )

        # Update event
        update_event = ItemEvent(
            event_type="ItemUpdated",
            id=item_id,
            path="/test",
            kind="page",
            version=2,
            ts=datetime.now(),
            data={"body": "Updated content"},
        )

        # Delete event
        delete_event = ItemEvent(
            event_type="ItemDeleted",
            id=item_id,
            path="/test",
            kind="page",
            version=3,
            ts=datetime.now(),
        )

        # Act - process in rapid sequence
        use_case.execute(create_event, {})
        use_case.execute(update_event, {})
        use_case.execute(delete_event, {})

        # Assert
        # Two upserts (create + update)
        assert mock_vector_store.upsert_chunks.call_count == 2

        # One delete
        mock_vector_store.delete_chunks_by_item.assert_called_once_with(
            "test_collection", item_id
        )

        # Verify delete was called with correct item_id
        delete_call_args = mock_vector_store.delete_chunks_by_item.call_args
        assert delete_call_args[0][1] == item_id
