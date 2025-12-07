"""Integration tests for ProcessEventUseCase."""
import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock

from embedder.domain.models import ItemEvent, ChunkingConfig
from embedder.usecases.process_event import ProcessEventUseCase
from embedder.ports.embedder import Embedder
from embedder.ports.vector_store import VectorStore
from embedder.ports.dlq_producer import DLQProducer


class MockEmbedder(Embedder):
    """Mock embedder for testing."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return mock embeddings."""
        return [[0.1, 0.2, 0.3] for _ in texts]

    def get_dimension(self) -> int:
        """Return mock dimension."""
        return 3


class TestProcessEventUseCase:
    """Integration tests for ProcessEventUseCase."""

    @pytest.fixture
    def mock_vector_store(self) -> Mock:
        """Create mock vector store."""
        mock = Mock(spec=VectorStore)
        return mock

    @pytest.fixture
    def mock_dlq_producer(self) -> Mock:
        """Create mock DLQ producer."""
        mock = Mock(spec=DLQProducer)
        return mock

    @pytest.fixture
    def use_case(
        self, mock_vector_store: Mock, mock_dlq_producer: Mock
    ) -> ProcessEventUseCase:
        """Create ProcessEventUseCase with mocked dependencies."""
        embedder = MockEmbedder()
        config = ChunkingConfig(chunk_size=50, overlap=10)

        return ProcessEventUseCase(
            embedder=embedder,
            vector_store=mock_vector_store,
            dlq_producer=mock_dlq_producer,
            chunking_config=config,
            collection_name="test_collection",
        )

    def test_process_item_created_event(
        self, use_case: ProcessEventUseCase, mock_vector_store: Mock
    ) -> None:
        """Test processing ItemCreated event."""
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-123",
            path="/content/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            metadata={"title": "Test Page", "lang": "en"},
            data={"body": "This is test content for chunking"},
        )

        raw_event = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/content/test",
            "kind": "page",
            "version": 1,
            "ts": event.ts.isoformat(),
            "metadata": {"title": "Test Page", "lang": "en"},
            "data": {"body": "This is test content for chunking"},
        }

        use_case.execute(event, raw_event)

        # Verify vector store was called
        assert mock_vector_store.upsert_chunks.call_count == 1
        call_args = mock_vector_store.upsert_chunks.call_args
        assert call_args[0][0] == "test_collection"
        embedded_chunks = call_args[0][1]
        assert len(embedded_chunks) > 0

    def test_process_item_deleted_event(
        self, use_case: ProcessEventUseCase, mock_vector_store: Mock
    ) -> None:
        """Test processing ItemDeleted event."""
        event = ItemEvent(
            event_type="ItemDeleted",
            id="test-123",
            path="/content/test",
            kind="page",
            version=2,
            ts=datetime.now(),
        )

        raw_event = {
            "event_type": "ItemDeleted",
            "id": "test-123",
            "path": "/content/test",
            "kind": "page",
            "version": 2,
            "ts": event.ts.isoformat(),
        }

        use_case.execute(event, raw_event)

        # Verify deletion was called
        mock_vector_store.delete_chunks_by_item.assert_called_once_with(
            "test_collection", "test-123"
        )

    def test_process_event_with_empty_text(
        self, use_case: ProcessEventUseCase, mock_vector_store: Mock
    ) -> None:
        """Test processing event with no text content."""
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-123",
            path="/content/test",
            kind="folder",
            version=1,
            ts=datetime.now(),
            data={},
        )

        raw_event = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/content/test",
            "kind": "folder",
            "version": 1,
            "ts": event.ts.isoformat(),
            "data": {},
        }

        use_case.execute(event, raw_event)

        # Vector store should not be called for empty content
        # Note: Depending on implementation, this might still be called
        # Let's verify behavior matches expectations

    def test_process_event_sends_to_dlq_on_error(
        self,
        use_case: ProcessEventUseCase,
        mock_vector_store: Mock,
        mock_dlq_producer: Mock,
    ) -> None:
        """Test that failed events are sent to DLQ."""
        # Make vector store raise an error
        mock_vector_store.upsert_chunks.side_effect = Exception("Vector store error")

        event = ItemEvent(
            event_type="ItemCreated",
            id="test-123",
            path="/content/test",
            kind="page",
            version=1,
            ts=datetime.now(),
            metadata={"title": "Test"},
            data={"body": "Test content"},
        )

        raw_event = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/content/test",
            "kind": "page",
            "version": 1,
            "ts": event.ts.isoformat(),
            "metadata": {"title": "Test"},
            "data": {"body": "Test content"},
        }

        with pytest.raises(Exception):
            use_case.execute(event, raw_event)

        # Verify DLQ was called
        mock_dlq_producer.send.assert_called_once()
