"""
Comprehensive tests for RAG domain models following Clean Architecture.

Tests verify:
- Domain invariants
- Value object behavior
- Business rules
- Immutability
- Type safety

NO infrastructure dependencies - pure domain testing.
"""

import pytest
from rag.domain.models import ItemMetadata, DocumentChunk, Query, Source, RAGResponse


class TestItemMetadataDomainModel:
    """Test ItemMetadata value object."""

    def test_valid_item_metadata_creation(self) -> None:
        """Test creating valid item metadata."""
        metadata = ItemMetadata(
            item_id="item-123",
            path="/docs/guide",
            kind="page",
            lang="en",
            title="User Guide",
        )

        assert metadata.item_id == "item-123"
        assert metadata.path == "/docs/guide"
        assert metadata.kind == "page"
        assert metadata.lang == "en"
        assert metadata.title == "User Guide"

    def test_metadata_with_optional_none_values(self) -> None:
        """Test metadata with optional fields as None."""
        metadata = ItemMetadata(
            item_id="item-456",
            path="/data/report",
            kind="report",
            lang=None,
            title=None,
        )

        assert metadata.item_id == "item-456"
        assert metadata.lang is None
        assert metadata.title is None

    def test_metadata_item_id_cannot_be_empty(self) -> None:
        """Test domain invariant: item_id cannot be empty."""
        with pytest.raises(ValueError, match="item_id cannot be empty"):
            ItemMetadata(
                item_id="",
                path="/test",
                kind="doc",
            )

    def test_metadata_path_cannot_be_empty(self) -> None:
        """Test domain invariant: path cannot be empty."""
        with pytest.raises(ValueError, match="path cannot be empty"):
            ItemMetadata(
                item_id="item-1",
                path="",
                kind="doc",
            )

    def test_metadata_kind_cannot_be_empty(self) -> None:
        """Test domain invariant: kind cannot be empty."""
        with pytest.raises(ValueError, match="kind cannot be empty"):
            ItemMetadata(
                item_id="item-1",
                path="/test",
                kind="",
            )

    def test_metadata_immutability(self) -> None:
        """Test that ItemMetadata is immutable."""
        metadata = ItemMetadata(
            item_id="item-1",
            path="/test",
            kind="doc",
        )

        with pytest.raises(AttributeError):
            metadata.item_id = "new-id"  # type: ignore

        with pytest.raises(AttributeError):
            metadata.path = "/new-path"  # type: ignore


class TestDocumentChunkDomainModel:
    """Test DocumentChunk value object."""

    def test_valid_chunk_creation(self) -> None:
        """Test creating a valid document chunk."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/docs/api",
            kind="page",
            lang="en",
            title="API Reference",
        )

        chunk = DocumentChunk(
            item_id="doc-1",
            chunk_id=0,
            text="This is the introduction to the API documentation.",
            metadata=metadata,
            score=0.85,
        )

        assert chunk.item_id == "doc-1"
        assert chunk.chunk_id == 0
        assert chunk.text == "This is the introduction to the API documentation."
        assert chunk.metadata == metadata
        assert chunk.score == 0.85

    def test_chunk_default_score_is_zero(self) -> None:
        """Test that default score is 0.0."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        chunk = DocumentChunk(
            item_id="doc-1",
            chunk_id=1,
            text="Test content",
            metadata=metadata,
        )

        assert chunk.score == 0.0

    def test_chunk_text_cannot_be_empty(self) -> None:
        """Test domain invariant: text cannot be empty."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        with pytest.raises(ValueError, match="text cannot be empty"):
            DocumentChunk(
                item_id="doc-1",
                chunk_id=0,
                text="",
                metadata=metadata,
            )

    def test_chunk_text_whitespace_only_rejected(self) -> None:
        """Test that whitespace-only text is rejected."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        with pytest.raises(ValueError, match="text cannot be empty"):
            DocumentChunk(
                item_id="doc-1",
                chunk_id=0,
                text="   \n\t  ",
                metadata=metadata,
            )

    def test_chunk_id_cannot_be_negative(self) -> None:
        """Test domain invariant: chunk_id must be non-negative."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        with pytest.raises(ValueError, match="chunk_id must be non-negative"):
            DocumentChunk(
                item_id="doc-1",
                chunk_id=-1,
                text="Valid text",
                metadata=metadata,
            )

    def test_chunk_score_must_be_between_0_and_1(self) -> None:
        """Test domain invariant: score must be in [0, 1] range."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        # Score too low
        with pytest.raises(ValueError, match="score must be between 0 and 1"):
            DocumentChunk(
                item_id="doc-1",
                chunk_id=0,
                text="Test",
                metadata=metadata,
                score=-0.1,
            )

        # Score too high
        with pytest.raises(ValueError, match="score must be between 0 and 1"):
            DocumentChunk(
                item_id="doc-1",
                chunk_id=0,
                text="Test",
                metadata=metadata,
                score=1.5,
            )

    def test_chunk_score_at_boundaries(self) -> None:
        """Test score at exact boundary values."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        # Minimum boundary
        chunk_min = DocumentChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            metadata=metadata,
            score=0.0,
        )
        assert chunk_min.score == 0.0

        # Maximum boundary
        chunk_max = DocumentChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            metadata=metadata,
            score=1.0,
        )
        assert chunk_max.score == 1.0

    def test_chunk_with_score_method(self) -> None:
        """Test domain method: with_score returns new instance."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        original = DocumentChunk(
            item_id="doc-1",
            chunk_id=5,
            text="Original chunk text",
            metadata=metadata,
            score=0.5,
        )

        updated = original.with_score(0.95)

        # Original unchanged (immutability)
        assert original.score == 0.5

        # New instance has updated score
        assert updated.score == 0.95

        # Other fields preserved
        assert updated.item_id == "doc-1"
        assert updated.chunk_id == 5
        assert updated.text == "Original chunk text"
        assert updated.metadata == metadata

    def test_chunk_citation_format(self) -> None:
        """Test domain method: citation formatting."""
        metadata = ItemMetadata(
            item_id="doc-123",
            path="/test",
            kind="doc",
        )

        chunk = DocumentChunk(
            item_id="doc-123",
            chunk_id=42,
            text="Test content",
            metadata=metadata,
        )

        citation = chunk.citation()
        assert citation == "[doc-123:42]"

    def test_chunk_immutability(self) -> None:
        """Test that DocumentChunk is immutable."""
        metadata = ItemMetadata(
            item_id="doc-1",
            path="/test",
            kind="doc",
        )

        chunk = DocumentChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            metadata=metadata,
            score=0.8,
        )

        with pytest.raises(AttributeError):
            chunk.score = 0.9  # type: ignore

        with pytest.raises(AttributeError):
            chunk.text = "New text"  # type: ignore


class TestQueryDomainModel:
    """Test Query value object."""

    def test_valid_query_creation(self) -> None:
        """Test creating a valid query."""
        query = Query(
            text="How do I configure authentication?",
            kind="page",
            lang="en",
            top_k=10,
            client_id="client-123",
            project_id="proj-456",
        )

        assert query.text == "How do I configure authentication?"
        assert query.kind == "page"
        assert query.lang == "en"
        assert query.top_k == 10
        assert query.client_id == "client-123"
        assert query.project_id == "proj-456"

    def test_query_default_values(self) -> None:
        """Test query with default values."""
        query = Query(text="Simple query")

        assert query.text == "Simple query"
        assert query.kind is None
        assert query.lang is None
        assert query.top_k == 8
        assert query.client_id is None
        assert query.project_id is None

    def test_query_text_cannot_be_empty(self) -> None:
        """Test domain invariant: query text cannot be empty."""
        with pytest.raises(ValueError, match="query text cannot be empty"):
            Query(text="")

    def test_query_text_whitespace_only_rejected(self) -> None:
        """Test that whitespace-only query is rejected."""
        with pytest.raises(ValueError, match="query text cannot be empty"):
            Query(text="   \n\t   ")

    def test_query_top_k_must_be_positive(self) -> None:
        """Test domain invariant: top_k must be >= 1."""
        with pytest.raises(ValueError, match="top_k must be positive"):
            Query(text="test query", top_k=0)

        with pytest.raises(ValueError, match="top_k must be positive"):
            Query(text="test query", top_k=-5)

    def test_query_top_k_cannot_exceed_100(self) -> None:
        """Test domain invariant: top_k cannot exceed 100."""
        with pytest.raises(ValueError, match="top_k cannot exceed 100"):
            Query(text="test query", top_k=101)

        with pytest.raises(ValueError, match="top_k cannot exceed 100"):
            Query(text="test query", top_k=1000)

    def test_query_top_k_at_boundaries(self) -> None:
        """Test top_k at exact boundary values."""
        # Minimum
        query_min = Query(text="test", top_k=1)
        assert query_min.top_k == 1

        # Maximum
        query_max = Query(text="test", top_k=100)
        assert query_max.top_k == 100

    def test_query_client_id_cannot_be_empty_when_provided(self) -> None:
        """Test domain invariant: if client_id is provided, it cannot be empty."""
        with pytest.raises(ValueError, match="client_id cannot be empty when provided"):
            Query(text="test query", client_id="")

        with pytest.raises(ValueError, match="client_id cannot be empty when provided"):
            Query(text="test query", client_id="   ")

    def test_query_project_id_cannot_be_empty_when_provided(self) -> None:
        """Test domain invariant: if project_id is provided, it cannot be empty."""
        with pytest.raises(ValueError, match="project_id cannot be empty when provided"):
            Query(text="test query", project_id="")

        with pytest.raises(ValueError, match="project_id cannot be empty when provided"):
            Query(text="test query", project_id="   ")

    def test_query_none_vs_empty_string_for_optional_fields(self) -> None:
        """Test that None is acceptable but empty string is not for optional IDs."""
        # None is fine
        query_none = Query(text="test", client_id=None, project_id=None)
        assert query_none.client_id is None
        assert query_none.project_id is None

        # Empty string is not
        with pytest.raises(ValueError):
            Query(text="test", client_id="")

    def test_query_immutability(self) -> None:
        """Test that Query is immutable."""
        query = Query(text="test query", top_k=5)

        with pytest.raises(AttributeError):
            query.text = "new text"  # type: ignore

        with pytest.raises(AttributeError):
            query.top_k = 10  # type: ignore


class TestSourceDomainModel:
    """Test Source reference value object."""

    def test_valid_source_creation(self) -> None:
        """Test creating a valid source reference."""
        source = Source(
            id="src-1",
            item_id="doc-123",
            chunk_id=5,
            path="/docs/api/auth",
            title="Authentication Guide",
            lang="en",
        )

        assert source.id == "src-1"
        assert source.item_id == "doc-123"
        assert source.chunk_id == 5
        assert source.path == "/docs/api/auth"
        assert source.title == "Authentication Guide"
        assert source.lang == "en"

    def test_source_with_optional_none_values(self) -> None:
        """Test source with optional fields as None."""
        source = Source(
            id="src-2",
            item_id="doc-456",
            chunk_id=0,
            path="/data",
            title=None,
            lang=None,
        )

        assert source.title is None
        assert source.lang is None

    def test_source_immutability(self) -> None:
        """Test that Source is immutable."""
        source = Source(
            id="src-1",
            item_id="doc-1",
            chunk_id=0,
            path="/test",
        )

        with pytest.raises(AttributeError):
            source.id = "new-id"  # type: ignore


class TestRAGResponseDomainModel:
    """Test RAGResponse aggregate."""

    def test_valid_rag_response_creation(self) -> None:
        """Test creating a valid RAG response."""
        query = Query(text="What is authentication?")

        sources = [
            Source(
                id="src-1",
                item_id="doc-1",
                chunk_id=0,
                path="/docs/auth",
                title="Auth Overview",
                lang="en",
            ),
            Source(
                id="src-2",
                item_id="doc-2",
                chunk_id=3,
                path="/docs/security",
                title="Security Guide",
                lang="en",
            ),
        ]

        response = RAGResponse(
            answer="Authentication is the process of verifying identity...",
            sources=sources,
            query=query,
        )

        assert response.answer == "Authentication is the process of verifying identity..."
        assert len(response.sources) == 2
        assert response.query == query

    def test_rag_response_answer_cannot_be_empty(self) -> None:
        """Test domain invariant: answer cannot be empty."""
        query = Query(text="test query")
        sources = []

        with pytest.raises(ValueError, match="answer cannot be empty"):
            RAGResponse(
                answer="",
                sources=sources,
                query=query,
            )

    def test_rag_response_answer_whitespace_only_rejected(self) -> None:
        """Test that whitespace-only answer is rejected."""
        query = Query(text="test query")
        sources = []

        with pytest.raises(ValueError, match="answer cannot be empty"):
            RAGResponse(
                answer="   \n\t   ",
                sources=sources,
                query=query,
            )

    def test_rag_response_with_empty_sources(self) -> None:
        """Test RAG response with no sources (valid scenario)."""
        query = Query(text="test query")

        response = RAGResponse(
            answer="I don't have enough information to answer that.",
            sources=[],
            query=query,
        )

        assert len(response.sources) == 0
        assert response.answer

    def test_rag_response_immutability(self) -> None:
        """Test that RAGResponse is immutable."""
        query = Query(text="test")
        response = RAGResponse(
            answer="Test answer",
            sources=[],
            query=query,
        )

        with pytest.raises(AttributeError):
            response.answer = "New answer"  # type: ignore

        with pytest.raises(AttributeError):
            response.query = Query(text="different")  # type: ignore


class TestDomainModelComposition:
    """Test composition and relationships between domain models."""

    def test_document_chunk_contains_item_metadata(self) -> None:
        """Test that DocumentChunk properly composes ItemMetadata."""
        metadata = ItemMetadata(
            item_id="doc-complex",
            path="/complex/document",
            kind="technical_doc",
            lang="en",
            title="Complex Technical Documentation",
        )

        chunk = DocumentChunk(
            item_id="doc-complex",
            chunk_id=7,
            text="This is a complex technical explanation.",
            metadata=metadata,
            score=0.92,
        )

        # Verify composition
        assert chunk.metadata.item_id == "doc-complex"
        assert chunk.metadata.path == "/complex/document"
        assert chunk.metadata.title == "Complex Technical Documentation"

    def test_rag_response_contains_query_and_sources(self) -> None:
        """Test RAGResponse composition with Query and Sources."""
        query = Query(
            text="Explain microservices architecture",
            kind="page",
            lang="en",
            top_k=5,
        )

        sources = [
            Source(
                id="s1",
                item_id="arch-doc",
                chunk_id=0,
                path="/architecture/microservices",
                title="Microservices Overview",
                lang="en",
            ),
            Source(
                id="s2",
                item_id="best-practices",
                chunk_id=2,
                path="/best-practices",
                title="Design Patterns",
                lang="en",
            ),
        ]

        response = RAGResponse(
            answer="Microservices architecture is a design pattern...",
            sources=sources,
            query=query,
        )

        # Verify full composition
        assert response.query.text == "Explain microservices architecture"
        assert response.query.top_k == 5
        assert len(response.sources) == 2
        assert response.sources[0].title == "Microservices Overview"
        assert response.sources[1].chunk_id == 2
