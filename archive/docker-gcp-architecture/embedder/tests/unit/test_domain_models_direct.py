"""
Comprehensive tests for Embedder domain models following Clean Architecture.

Tests verify:
- Domain invariants
- Value object behavior
- Business rules
- Immutability
- Pure function behavior

NO infrastructure dependencies - pure domain testing.
"""

import pytest
from datetime import datetime
from embedder.domain.models import ItemEvent, TextChunk, EmbeddedChunk, ChunkingConfig
from embedder.domain.chunker import chunk_text, extract_text_from_event


class TestItemEventDomainModel:
    """Test ItemEvent domain model."""

    def test_valid_item_created_event(self) -> None:
        """Test creating a valid ItemCreated event."""
        event = ItemEvent(
            event_type="ItemCreated",
            id="item-123",
            path="/docs/guide",
            kind="page",
            version=1,
            ts=datetime(2025, 10, 20, 10, 0, 0),
            parent_id=None,
            metadata={"title": "Guide", "lang": "en"},
            data={"body": "Content here"},
        )

        assert event.event_type == "ItemCreated"
        assert event.id == "item-123"
        assert event.path == "/docs/guide"
        assert event.kind == "page"
        assert event.version == 1
        assert event.metadata["title"] == "Guide"

    def test_valid_item_updated_event(self) -> None:
        """Test ItemUpdated event type."""
        event = ItemEvent(
            event_type="ItemUpdated",
            id="item-456",
            path="/data/report",
            kind="report",
            version=5,
            ts=datetime.utcnow(),
        )

        assert event.event_type == "ItemUpdated"
        assert event.version == 5

    def test_valid_item_deleted_event(self) -> None:
        """Test ItemDeleted event type."""
        event = ItemEvent(
            event_type="ItemDeleted",
            id="item-789",
            path="/deleted",
            kind="doc",
            version=1,
            ts=datetime.utcnow(),
        )

        assert event.event_type == "ItemDeleted"

    def test_invalid_event_type_rejected(self) -> None:
        """Test domain invariant: event_type must be valid."""
        with pytest.raises(ValueError, match="Invalid event_type: InvalidType"):
            ItemEvent(
                event_type="InvalidType",
                id="item-1",
                path="/test",
                kind="doc",
                version=1,
                ts=datetime.utcnow(),
            )

    def test_event_id_cannot_be_empty(self) -> None:
        """Test domain invariant: id cannot be empty."""
        with pytest.raises(ValueError, match="id cannot be empty"):
            ItemEvent(
                event_type="ItemCreated",
                id="",
                path="/test",
                kind="doc",
                version=1,
                ts=datetime.utcnow(),
            )

    def test_event_version_must_be_at_least_one(self) -> None:
        """Test domain invariant: version must be >= 1."""
        with pytest.raises(ValueError, match="version must be >= 1"):
            ItemEvent(
                event_type="ItemCreated",
                id="item-1",
                path="/test",
                kind="doc",
                version=0,
                ts=datetime.utcnow(),
            )

    def test_event_version_negative_rejected(self) -> None:
        """Test that negative versions are rejected."""
        with pytest.raises(ValueError, match="version must be >= 1"):
            ItemEvent(
                event_type="ItemCreated",
                id="item-1",
                path="/test",
                kind="doc",
                version=-3,
                ts=datetime.utcnow(),
            )

    def test_event_with_parent_id(self) -> None:
        """Test event with parent relationship."""
        event = ItemEvent(
            event_type="ItemCreated",
            id="child-1",
            path="/parent/child",
            kind="page",
            version=1,
            ts=datetime.utcnow(),
            parent_id="parent-123",
        )

        assert event.parent_id == "parent-123"

    def test_event_immutability(self) -> None:
        """Test that ItemEvent is immutable."""
        event = ItemEvent(
            event_type="ItemCreated",
            id="item-1",
            path="/test",
            kind="doc",
            version=1,
            ts=datetime.utcnow(),
        )

        with pytest.raises(AttributeError):
            event.id = "new-id"  # type: ignore

        with pytest.raises(AttributeError):
            event.version = 2  # type: ignore


class TestTextChunkDomainModel:
    """Test TextChunk value object."""

    def test_valid_text_chunk_creation(self) -> None:
        """Test creating a valid text chunk."""
        chunk = TextChunk(
            item_id="doc-123",
            chunk_id=5,
            text="This is a chunk of text from the document.",
            kind="page",
            path="/docs/api",
            version=2,
            ts=datetime(2025, 10, 20, 12, 0, 0),
            title="API Documentation",
            lang="en",
        )

        assert chunk.item_id == "doc-123"
        assert chunk.chunk_id == 5
        assert chunk.text == "This is a chunk of text from the document."
        assert chunk.kind == "page"
        assert chunk.path == "/docs/api"
        assert chunk.version == 2
        assert chunk.title == "API Documentation"
        assert chunk.lang == "en"

    def test_chunk_with_optional_none_values(self) -> None:
        """Test chunk with optional fields as None."""
        chunk = TextChunk(
            item_id="doc-456",
            chunk_id=0,
            text="Simple text chunk",
            kind="report",
            path="/reports",
            version=1,
            ts=datetime.utcnow(),
            title=None,
            lang=None,
        )

        assert chunk.title is None
        assert chunk.lang is None

    def test_chunk_text_cannot_be_empty(self) -> None:
        """Test domain invariant: text cannot be empty."""
        with pytest.raises(ValueError, match="text cannot be empty"):
            TextChunk(
                item_id="doc-1",
                chunk_id=0,
                text="",
                kind="doc",
                path="/test",
                version=1,
                ts=datetime.utcnow(),
            )

    def test_chunk_text_whitespace_only_rejected(self) -> None:
        """Test that whitespace-only text is rejected."""
        with pytest.raises(ValueError, match="text cannot be empty"):
            TextChunk(
                item_id="doc-1",
                chunk_id=0,
                text="   \n\t  ",
                kind="doc",
                path="/test",
                version=1,
                ts=datetime.utcnow(),
            )

    def test_chunk_id_cannot_be_negative(self) -> None:
        """Test domain invariant: chunk_id must be >= 0."""
        with pytest.raises(ValueError, match="chunk_id must be >= 0"):
            TextChunk(
                item_id="doc-1",
                chunk_id=-1,
                text="Valid text",
                kind="doc",
                path="/test",
                version=1,
                ts=datetime.utcnow(),
            )

    def test_chunk_id_zero_is_valid(self) -> None:
        """Test that chunk_id can be 0 (first chunk)."""
        chunk = TextChunk(
            item_id="doc-1",
            chunk_id=0,
            text="First chunk",
            kind="doc",
            path="/test",
            version=1,
            ts=datetime.utcnow(),
        )

        assert chunk.chunk_id == 0

    def test_chunk_immutability(self) -> None:
        """Test that TextChunk is immutable."""
        chunk = TextChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            kind="doc",
            path="/test",
            version=1,
            ts=datetime.utcnow(),
        )

        with pytest.raises(AttributeError):
            chunk.text = "New text"  # type: ignore

        with pytest.raises(AttributeError):
            chunk.chunk_id = 5  # type: ignore


class TestEmbeddedChunkDomainModel:
    """Test EmbeddedChunk composition."""

    def test_valid_embedded_chunk_creation(self) -> None:
        """Test creating an embedded chunk with vector."""
        text_chunk = TextChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Sample text for embedding",
            kind="page",
            path="/docs",
            version=1,
            ts=datetime.utcnow(),
        )

        vector = [0.1, 0.2, 0.3, 0.4, 0.5]

        embedded = EmbeddedChunk(
            chunk=text_chunk,
            vector=vector,
        )

        assert embedded.chunk == text_chunk
        assert embedded.vector == vector
        assert len(embedded.vector) == 5

    def test_embedded_chunk_vector_cannot_be_empty(self) -> None:
        """Test domain invariant: vector cannot be empty."""
        text_chunk = TextChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            kind="doc",
            path="/test",
            version=1,
            ts=datetime.utcnow(),
        )

        with pytest.raises(ValueError, match="vector cannot be empty"):
            EmbeddedChunk(
                chunk=text_chunk,
                vector=[],
            )

    def test_embedded_chunk_vector_must_contain_numbers(self) -> None:
        """Test domain invariant: vector must contain only numbers."""
        text_chunk = TextChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            kind="doc",
            path="/test",
            version=1,
            ts=datetime.utcnow(),
        )

        with pytest.raises(ValueError, match="vector must contain only numbers"):
            EmbeddedChunk(
                chunk=text_chunk,
                vector=[0.1, 0.2, "invalid", 0.4],  # type: ignore
            )

    def test_embedded_chunk_accepts_integers_and_floats(self) -> None:
        """Test that vector can contain both int and float."""
        text_chunk = TextChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            kind="doc",
            path="/test",
            version=1,
            ts=datetime.utcnow(),
        )

        # Mix of int and float
        embedded = EmbeddedChunk(
            chunk=text_chunk,
            vector=[1, 2.5, 3, 4.7, 5.0],
        )

        assert embedded.vector == [1, 2.5, 3, 4.7, 5.0]

    def test_embedded_chunk_immutability(self) -> None:
        """Test that EmbeddedChunk is immutable."""
        text_chunk = TextChunk(
            item_id="doc-1",
            chunk_id=0,
            text="Test",
            kind="doc",
            path="/test",
            version=1,
            ts=datetime.utcnow(),
        )

        embedded = EmbeddedChunk(
            chunk=text_chunk,
            vector=[0.1, 0.2, 0.3],
        )

        with pytest.raises(AttributeError):
            embedded.vector = [0.5, 0.6, 0.7]  # type: ignore

        with pytest.raises(AttributeError):
            embedded.chunk = text_chunk  # type: ignore


class TestChunkingConfigDomainModel:
    """Test ChunkingConfig value object."""

    def test_default_chunking_config(self) -> None:
        """Test default chunking configuration."""
        config = ChunkingConfig()

        assert config.chunk_size == 800
        assert config.overlap == 100

    def test_custom_chunking_config(self) -> None:
        """Test custom chunking configuration."""
        config = ChunkingConfig(chunk_size=500, overlap=50)

        assert config.chunk_size == 500
        assert config.overlap == 50

    def test_chunk_size_must_be_positive(self) -> None:
        """Test domain invariant: chunk_size must be >= 1."""
        with pytest.raises(ValueError, match="chunk_size must be >= 1"):
            ChunkingConfig(chunk_size=0, overlap=10)

    def test_chunk_size_negative_rejected(self) -> None:
        """Test that negative chunk_size is rejected."""
        with pytest.raises(ValueError, match="chunk_size must be >= 1"):
            ChunkingConfig(chunk_size=-100, overlap=10)

    def test_overlap_must_be_non_negative(self) -> None:
        """Test domain invariant: overlap must be >= 0."""
        with pytest.raises(ValueError, match="overlap must be >= 0"):
            ChunkingConfig(chunk_size=100, overlap=-5)

    def test_overlap_zero_is_valid(self) -> None:
        """Test that overlap can be 0 (no overlap)."""
        config = ChunkingConfig(chunk_size=100, overlap=0)

        assert config.overlap == 0

    def test_overlap_must_be_less_than_chunk_size(self) -> None:
        """Test domain invariant: overlap must be < chunk_size."""
        with pytest.raises(ValueError, match="overlap .* must be < chunk_size"):
            ChunkingConfig(chunk_size=100, overlap=100)

        with pytest.raises(ValueError, match="overlap .* must be < chunk_size"):
            ChunkingConfig(chunk_size=100, overlap=150)

    def test_overlap_at_boundary(self) -> None:
        """Test overlap just below chunk_size boundary."""
        config = ChunkingConfig(chunk_size=100, overlap=99)

        assert config.overlap == 99

    def test_chunking_config_immutability(self) -> None:
        """Test that ChunkingConfig is immutable."""
        config = ChunkingConfig(chunk_size=500, overlap=50)

        with pytest.raises(AttributeError):
            config.chunk_size = 600  # type: ignore

        with pytest.raises(AttributeError):
            config.overlap = 100  # type: ignore


class TestChunkTextPureFunction:
    """Test chunk_text pure function (domain logic)."""

    def test_chunk_text_basic_chunking(self) -> None:
        """Test basic text chunking."""
        config = ChunkingConfig(chunk_size=10, overlap=2)
        text = "hello world test"

        chunks = chunk_text(text, config)

        assert len(chunks) > 0
        assert all(isinstance(chunk, str) for chunk in chunks)

    def test_chunk_text_normalizes_whitespace(self) -> None:
        """Test that chunk_text normalizes multiple whitespaces."""
        config = ChunkingConfig(chunk_size=20, overlap=0)
        text = "hello    world\n\ntest   data"

        chunks = chunk_text(text, config)

        # All chunks should have single spaces
        for chunk in chunks:
            assert "  " not in chunk
            assert "\n" not in chunk

    def test_chunk_text_empty_input_returns_empty_list(self) -> None:
        """Test that empty text returns empty list."""
        config = ChunkingConfig(chunk_size=100, overlap=10)

        chunks = chunk_text("", config)

        assert chunks == []

    def test_chunk_text_whitespace_only_returns_empty_list(self) -> None:
        """Test that whitespace-only text returns empty list."""
        config = ChunkingConfig(chunk_size=100, overlap=10)

        chunks = chunk_text("   \n\t  ", config)

        assert chunks == []

    def test_chunk_text_respects_chunk_size(self) -> None:
        """Test that chunks don't exceed chunk_size."""
        config = ChunkingConfig(chunk_size=20, overlap=5)
        text = "a" * 100  # Long text

        chunks = chunk_text(text, config)

        for chunk in chunks:
            assert len(chunk) <= config.chunk_size

    def test_chunk_text_with_zero_overlap(self) -> None:
        """Test chunking with no overlap."""
        config = ChunkingConfig(chunk_size=5, overlap=0)
        text = "abcdefghij"

        chunks = chunk_text(text, config)

        assert len(chunks) == 2
        assert chunks[0] == "abcde"
        assert chunks[1] == "fghij"

    def test_chunk_text_with_overlap(self) -> None:
        """Test chunking with overlap."""
        config = ChunkingConfig(chunk_size=10, overlap=3)
        text = "hello world testing"

        chunks = chunk_text(text, config)

        # Verify chunks exist and have content
        assert len(chunks) > 1
        for chunk in chunks:
            assert len(chunk) > 0

    def test_chunk_text_deterministic(self) -> None:
        """Test that chunk_text is deterministic (pure function)."""
        config = ChunkingConfig(chunk_size=50, overlap=10)
        text = "This is a test of the chunking functionality to ensure determinism."

        chunks1 = chunk_text(text, config)
        chunks2 = chunk_text(text, config)

        # Same input always produces same output
        assert chunks1 == chunks2

    def test_chunk_text_short_text(self) -> None:
        """Test chunking text shorter than chunk_size."""
        config = ChunkingConfig(chunk_size=100, overlap=10)
        text = "short"

        chunks = chunk_text(text, config)

        assert len(chunks) == 1
        assert chunks[0] == "short"

    def test_chunk_text_breaks_at_word_boundaries(self) -> None:
        """Test that chunking attempts to break at word boundaries."""
        config = ChunkingConfig(chunk_size=20, overlap=5)
        text = "The quick brown fox jumps over the lazy dog"

        chunks = chunk_text(text, config)

        # Verify chunks exist and have content
        assert len(chunks) > 0
        for chunk in chunks:
            assert len(chunk) > 0
            # Most chunks should not have excessive leading/trailing spaces
            assert len(chunk) - len(chunk.strip()) < 2


class TestExtractTextFromEventPureFunction:
    """Test extract_text_from_event pure function."""

    def test_extract_text_basic_event(self) -> None:
        """Test extracting text from basic event."""
        event_data = {
            "kind": "page",
            "path": "/docs/guide",
            "metadata": {"title": "User Guide", "lang": "en"},
            "data": {"body": "This is the guide content."},
        }

        text = extract_text_from_event(event_data)

        assert "page" in text
        assert "/docs/guide" in text
        assert "User Guide" in text
        assert "en" in text
        assert "This is the guide content." in text

    def test_extract_text_with_missing_fields(self) -> None:
        """Test extraction with missing optional fields."""
        event_data = {
            "kind": "report",
            "path": "/reports",
        }

        text = extract_text_from_event(event_data)

        assert "report" in text
        assert "/reports" in text

    def test_extract_text_with_none_metadata(self) -> None:
        """Test extraction when metadata is None."""
        event_data = {
            "kind": "doc",
            "path": "/test",
            "metadata": None,
            "data": None,
        }

        text = extract_text_from_event(event_data)

        assert "doc" in text
        assert "/test" in text

    def test_extract_text_prefers_body_over_text(self) -> None:
        """Test that body field is preferred over text field."""
        event_data = {
            "kind": "page",
            "path": "/test",
            "data": {"body": "Body content", "text": "Text content"},
        }

        text = extract_text_from_event(event_data)

        assert "Body content" in text

    def test_extract_text_uses_text_when_no_body(self) -> None:
        """Test that text field is used when body is absent."""
        event_data = {
            "kind": "page",
            "path": "/test",
            "data": {"text": "Text content"},
        }

        text = extract_text_from_event(event_data)

        assert "Text content" in text

    def test_extract_text_deterministic(self) -> None:
        """Test that extraction is deterministic (pure function)."""
        event_data = {
            "kind": "page",
            "path": "/docs",
            "metadata": {"title": "Test"},
            "data": {"body": "Content"},
        }

        text1 = extract_text_from_event(event_data)
        text2 = extract_text_from_event(event_data)

        assert text1 == text2

    def test_extract_text_empty_event(self) -> None:
        """Test extraction from minimal event."""
        event_data = {}

        text = extract_text_from_event(event_data)

        # Should return something (even if minimal)
        assert isinstance(text, str)
