"""Unit tests for domain models."""
import pytest

from rag.domain.models import (
    DocumentChunk,
    ItemMetadata,
    Query,
    RAGResponse,
    Source,
)


class TestItemMetadata:
    """Test ItemMetadata value object."""

    def test_create_valid_metadata(self) -> None:
        """Test creating valid metadata."""
        metadata = ItemMetadata(
            item_id="test-item",
            path="/content/test",
            kind="page",
            lang="en",
            title="Test Page",
        )

        assert metadata.item_id == "test-item"
        assert metadata.path == "/content/test"
        assert metadata.kind == "page"
        assert metadata.lang == "en"
        assert metadata.title == "Test Page"

    def test_metadata_is_immutable(self) -> None:
        """Test that metadata is frozen."""
        metadata = ItemMetadata(
            item_id="test", path="/test", kind="page"
        )

        with pytest.raises(AttributeError):
            metadata.item_id = "new-id"  # type: ignore

    def test_empty_item_id_raises(self) -> None:
        """Test that empty item_id raises ValueError."""
        with pytest.raises(ValueError, match="item_id cannot be empty"):
            ItemMetadata(item_id="", path="/test", kind="page")

    def test_empty_path_raises(self) -> None:
        """Test that empty path raises ValueError."""
        with pytest.raises(ValueError, match="path cannot be empty"):
            ItemMetadata(item_id="test", path="", kind="page")


class TestDocumentChunk:
    """Test DocumentChunk value object."""

    def test_create_valid_chunk(self) -> None:
        """Test creating valid chunk."""
        metadata = ItemMetadata(
            item_id="test", path="/test", kind="page"
        )
        chunk = DocumentChunk(
            item_id="test",
            chunk_id=0,
            text="Test content",
            metadata=metadata,
            score=0.95,
        )

        assert chunk.item_id == "test"
        assert chunk.chunk_id == 0
        assert chunk.text == "Test content"
        assert chunk.score == 0.95

    def test_empty_text_raises(self) -> None:
        """Test that empty text raises ValueError."""
        metadata = ItemMetadata(
            item_id="test", path="/test", kind="page"
        )

        with pytest.raises(ValueError, match="text cannot be empty"):
            DocumentChunk(
                item_id="test",
                chunk_id=0,
                text="   ",
                metadata=metadata,
            )

    def test_negative_chunk_id_raises(self) -> None:
        """Test that negative chunk_id raises ValueError."""
        metadata = ItemMetadata(
            item_id="test", path="/test", kind="page"
        )

        with pytest.raises(ValueError, match="chunk_id must be non-negative"):
            DocumentChunk(
                item_id="test",
                chunk_id=-1,
                text="Test",
                metadata=metadata,
            )

    def test_invalid_score_raises(self) -> None:
        """Test that invalid score raises ValueError."""
        metadata = ItemMetadata(
            item_id="test", path="/test", kind="page"
        )

        with pytest.raises(ValueError, match="score must be between 0 and 1"):
            DocumentChunk(
                item_id="test",
                chunk_id=0,
                text="Test",
                metadata=metadata,
                score=1.5,
            )

    def test_citation_format(self) -> None:
        """Test citation formatting."""
        metadata = ItemMetadata(
            item_id="test-item", path="/test", kind="page"
        )
        chunk = DocumentChunk(
            item_id="test-item",
            chunk_id=5,
            text="Test",
            metadata=metadata,
        )

        assert chunk.citation() == "[test-item:5]"

    def test_with_score(self) -> None:
        """Test creating new chunk with updated score."""
        metadata = ItemMetadata(
            item_id="test", path="/test", kind="page"
        )
        chunk = DocumentChunk(
            item_id="test",
            chunk_id=0,
            text="Test",
            metadata=metadata,
            score=0.5,
        )

        new_chunk = chunk.with_score(0.9)

        assert new_chunk.score == 0.9
        assert chunk.score == 0.5  # Original unchanged


class TestQuery:
    """Test Query value object."""

    def test_create_valid_query(self) -> None:
        """Test creating valid query."""
        query = Query(
            text="What is the meaning of life?",
            kind="page",
            lang="en",
            top_k=10,
        )

        assert query.text == "What is the meaning of life?"
        assert query.kind == "page"
        assert query.lang == "en"
        assert query.top_k == 10

    def test_empty_query_raises(self) -> None:
        """Test that empty query text raises ValueError."""
        with pytest.raises(ValueError, match="query text cannot be empty"):
            Query(text="   ")

    def test_invalid_top_k_raises(self) -> None:
        """Test that invalid top_k raises ValueError."""
        with pytest.raises(ValueError, match="top_k must be positive"):
            Query(text="test", top_k=0)

        with pytest.raises(ValueError, match="top_k cannot exceed 100"):
            Query(text="test", top_k=101)

    def test_default_top_k(self) -> None:
        """Test default top_k value."""
        query = Query(text="test")
        assert query.top_k == 8


class TestRAGResponse:
    """Test RAGResponse value object."""

    def test_create_valid_response(self) -> None:
        """Test creating valid RAG response."""
        query = Query(text="test")
        sources = [
            Source(
                id="item:0",
                item_id="item",
                chunk_id=0,
                path="/test",
            )
        ]
        response = RAGResponse(
            answer="This is the answer",
            sources=sources,
            query=query,
        )

        assert response.answer == "This is the answer"
        assert len(response.sources) == 1
        assert response.query == query

    def test_empty_answer_raises(self) -> None:
        """Test that empty answer raises ValueError."""
        query = Query(text="test")

        with pytest.raises(ValueError, match="answer cannot be empty"):
            RAGResponse(answer="   ", sources=[], query=query)
