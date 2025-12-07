"""Unit tests for RAG orchestrator service."""
import pytest
from unittest.mock import Mock, AsyncMock
from datetime import datetime

from rag.domain.models import Query, DocumentChunk, ItemMetadata
from rag.services.rag_orchestrator import RAGOrchestrator
from rag.services.retrieval_service import RetrievalService
from rag.services.generation_service import GenerationService


class TestRAGOrchestrator:
    """Test suite for RAGOrchestrator."""

    @pytest.fixture
    def mock_retrieval_service(self):
        """Create mock retrieval service."""
        return Mock(spec=RetrievalService)

    @pytest.fixture
    def mock_generation_service(self):
        """Create mock generation service."""
        return Mock(spec=GenerationService)

    @pytest.fixture
    def orchestrator(self, mock_retrieval_service, mock_generation_service):
        """Create RAGOrchestrator with mocked dependencies."""
        return RAGOrchestrator(
            retrieval_service=mock_retrieval_service,
            generation_service=mock_generation_service,
            enable_reranking=True,
        )

    @pytest.fixture
    def sample_query(self):
        """Create sample query."""
        return Query(text="What is Python?", kind="page", lang="en", top_k=5)

    @pytest.fixture
    def sample_chunks(self):
        """Create sample document chunks."""
        return [
            DocumentChunk(
                item_id="doc-1",
                chunk_id=0,
                text="Python is a programming language.",
                metadata=ItemMetadata(
                    item_id="doc-1",
                    path="/docs/python",
                    kind="page",
                    title="Python Introduction",
                    lang="en",
                ),
                score=0.95,
            ),
            DocumentChunk(
                item_id="doc-2",
                chunk_id=0,
                text="Python was created by Guido van Rossum.",
                metadata=ItemMetadata(
                    item_id="doc-2",
                    path="/docs/history",
                    kind="page",
                    title="Python History",
                    lang="en",
                ),
                score=0.85,
            ),
            DocumentChunk(
                item_id="doc-3",
                chunk_id=0,
                text="Python is widely used in data science.",
                metadata=ItemMetadata(
                    item_id="doc-3",
                    path="/docs/applications",
                    kind="page",
                    title="Python Applications",
                    lang="en",
                ),
                score=0.75,
            ),
        ]

    @pytest.mark.asyncio
    async def test_ask_with_results(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
        sample_chunks,
    ):
        """Test asking query with results."""
        # Arrange
        mock_retrieval_service.retrieve = AsyncMock(return_value=sample_chunks)
        mock_generation_service.generate = AsyncMock(
            return_value="Python is a programming language created by Guido van Rossum."
        )

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert
        assert response.answer.startswith("Python is a programming language")
        assert len(response.sources) == 3
        assert response.sources[0].item_id == "doc-1"
        assert response.query == sample_query
        mock_retrieval_service.retrieve.assert_called_once_with(
            sample_query, use_acl_filter=True
        )
        mock_generation_service.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_ask_with_no_results(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
    ):
        """Test asking query with no results returns fallback message."""
        # Arrange
        mock_retrieval_service.retrieve = AsyncMock(return_value=[])

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert
        assert (
            response.answer == "I don't have enough information to answer that question."
        )
        assert response.sources == []
        assert response.query == sample_query
        # Generation service should not be called
        mock_generation_service.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_ask_with_reranking_enabled(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
        sample_chunks,
    ):
        """Test reranking orders chunks by score (descending)."""
        # Arrange
        # Chunks are already ordered by score in fixture
        mock_retrieval_service.retrieve = AsyncMock(return_value=sample_chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert
        # Verify chunks passed to generation are ordered by score
        call_args = mock_generation_service.generate.call_args[0]
        chunks_passed = call_args[1]
        scores = [chunk.score for chunk in chunks_passed]
        assert scores == sorted(scores, reverse=True)
        assert scores[0] == 0.95  # Highest score first

    @pytest.mark.asyncio
    async def test_ask_with_reranking_disabled(
        self, mock_retrieval_service, mock_generation_service, sample_query, sample_chunks
    ):
        """Test with reranking disabled preserves original order."""
        # Arrange
        orchestrator = RAGOrchestrator(
            retrieval_service=mock_retrieval_service,
            generation_service=mock_generation_service,
            enable_reranking=False,
        )
        # Reverse order to test
        unordered_chunks = list(reversed(sample_chunks))
        mock_retrieval_service.retrieve = AsyncMock(return_value=unordered_chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert
        # Chunks should maintain retrieval order (not reranked)
        call_args = mock_generation_service.generate.call_args[0]
        chunks_passed = call_args[1]
        assert chunks_passed[0].item_id == "doc-3"  # Original reversed order

    @pytest.mark.asyncio
    async def test_chunk_to_source_conversion(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
        sample_chunks,
    ):
        """Test document chunk to source conversion."""
        # Arrange
        mock_retrieval_service.retrieve = AsyncMock(return_value=sample_chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert
        source = response.sources[0]
        assert source.id == "doc-1:0"
        assert source.item_id == "doc-1"
        assert source.chunk_id == 0
        assert source.path == "/docs/python"
        assert source.title == "Python Introduction"
        assert source.lang == "en"

    @pytest.mark.asyncio
    async def test_chunk_to_source_with_null_metadata(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
    ):
        """Test source conversion handles chunks with missing metadata."""
        # Arrange
        chunk_with_null_metadata = DocumentChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            metadata=None,  # Null metadata
            score=0.9,
        )
        mock_retrieval_service.retrieve = AsyncMock(
            return_value=[chunk_with_null_metadata]
        )
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert - should handle gracefully
        source = response.sources[0]
        assert source.path == "unknown"
        assert source.title is None
        assert source.lang is None

    @pytest.mark.asyncio
    async def test_rerank_with_equal_scores(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
    ):
        """Test reranking with equal scores maintains stable order."""
        # Arrange
        chunks = [
            DocumentChunk(
                item_id=f"doc-{i}",
                chunk_id=0,
                text=f"Text {i}",
                metadata=ItemMetadata(
                    item_id=f"doc-{i}", path="/test", kind="page"
                ),
                score=0.8,  # All equal scores
            )
            for i in range(5)
        ]
        mock_retrieval_service.retrieve = AsyncMock(return_value=chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert - order should be preserved (stable sort)
        assert len(response.sources) == 5
        for i in range(5):
            assert response.sources[i].item_id == f"doc-{i}"

    @pytest.mark.asyncio
    async def test_rerank_with_zero_scores(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
    ):
        """Test reranking handles zero scores."""
        # Arrange
        chunks = [
            DocumentChunk(
                item_id="doc-1",
                chunk_id=0,
                text="Text",
                metadata=ItemMetadata(item_id="doc-1", path="/test", kind="page"),
                score=0.0,
            )
        ]
        mock_retrieval_service.retrieve = AsyncMock(return_value=chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(sample_query)

        # Assert - should still process
        assert len(response.sources) == 1

    @pytest.mark.asyncio
    async def test_ask_passes_query_to_generation(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
        sample_chunks,
    ):
        """Test orchestrator passes query to generation service."""
        # Arrange
        mock_retrieval_service.retrieve = AsyncMock(return_value=sample_chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        await orchestrator.ask(sample_query)

        # Assert
        call_args = mock_generation_service.generate.call_args[0]
        assert call_args[0] == sample_query  # First arg is query

    @pytest.mark.asyncio
    async def test_ask_with_long_query_text(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_chunks,
    ):
        """Test asking with extremely long query text (boundary test)."""
        # Arrange
        long_query = Query(text="What is " + "Python " * 1000, top_k=5)
        mock_retrieval_service.retrieve = AsyncMock(return_value=sample_chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(long_query)

        # Assert - should handle long queries
        assert response.answer == "Answer"

    @pytest.mark.asyncio
    async def test_ask_with_special_characters_in_query(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_chunks,
    ):
        """Test asking with special characters in query."""
        # Arrange
        query = Query(text="What is <Python> & 'programming'?", top_k=5)
        mock_retrieval_service.retrieve = AsyncMock(return_value=sample_chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        response = await orchestrator.ask(query)

        # Assert
        assert response.query.text == "What is <Python> & 'programming'?"

    @pytest.mark.asyncio
    async def test_ask_uses_acl_filtering(
        self,
        orchestrator,
        mock_retrieval_service,
        mock_generation_service,
        sample_query,
        sample_chunks,
    ):
        """Test orchestrator enables ACL filtering by default."""
        # Arrange
        mock_retrieval_service.retrieve = AsyncMock(return_value=sample_chunks)
        mock_generation_service.generate = AsyncMock(return_value="Answer")

        # Act
        await orchestrator.ask(sample_query)

        # Assert
        call_kwargs = mock_retrieval_service.retrieve.call_args[1]
        assert call_kwargs["use_acl_filter"] is True
