"""Unit tests for domain models."""
import pytest
from datetime import datetime

from embedder.domain.models import ItemEvent, TextChunk, EmbeddedChunk, ChunkingConfig


class TestItemEvent:
    """Test suite for ItemEvent domain model."""

    def test_create_valid_event(self) -> None:
        """Test creating a valid ItemEvent."""
        event = ItemEvent(
            event_type="ItemCreated",
            id="test-123",
            path="/content/test",
            kind="page",
            version=1,
            ts=datetime.now(),
        )

        assert event.event_type == "ItemCreated"
        assert event.id == "test-123"
        assert event.version == 1

    def test_event_immutability(self) -> None:
        """Test that ItemEvent is immutable."""
        event = ItemEvent(
            event_type="ItemCreated",
            id="test",
            path="/test",
            kind="page",
            version=1,
            ts=datetime.now(),
        )

        with pytest.raises(Exception):  # FrozenInstanceError
            event.version = 2  # type: ignore

    def test_invalid_event_type(self) -> None:
        """Test that invalid event type raises ValueError."""
        with pytest.raises(ValueError, match="Invalid event_type"):
            ItemEvent(
                event_type="InvalidType",
                id="test",
                path="/test",
                kind="page",
                version=1,
                ts=datetime.now(),
            )

    def test_empty_id(self) -> None:
        """Test that empty ID raises ValueError."""
        with pytest.raises(ValueError, match="id cannot be empty"):
            ItemEvent(
                event_type="ItemCreated",
                id="",
                path="/test",
                kind="page",
                version=1,
                ts=datetime.now(),
            )

    def test_invalid_version(self) -> None:
        """Test that version < 1 raises ValueError."""
        with pytest.raises(ValueError, match="version must be >= 1"):
            ItemEvent(
                event_type="ItemCreated",
                id="test",
                path="/test",
                kind="page",
                version=0,
                ts=datetime.now(),
            )


class TestTextChunk:
    """Test suite for TextChunk domain model."""

    def test_create_valid_chunk(self) -> None:
        """Test creating a valid TextChunk."""
        chunk = TextChunk(
            item_id="test-123",
            chunk_id=0,
            text="This is a test chunk",
            kind="page",
            path="/test",
            version=1,
            ts=datetime.now(),
        )

        assert chunk.item_id == "test-123"
        assert chunk.chunk_id == 0
        assert chunk.text == "This is a test chunk"

    def test_chunk_immutability(self) -> None:
        """Test that TextChunk is immutable."""
        chunk = TextChunk(
            item_id="test",
            chunk_id=0,
            text="test",
            kind="page",
            path="/test",
            version=1,
            ts=datetime.now(),
        )

        with pytest.raises(Exception):
            chunk.text = "modified"  # type: ignore

    def test_empty_text(self) -> None:
        """Test that empty text raises ValueError."""
        with pytest.raises(ValueError, match="text cannot be empty"):
            TextChunk(
                item_id="test",
                chunk_id=0,
                text="   ",  # Whitespace only
                kind="page",
                path="/test",
                version=1,
                ts=datetime.now(),
            )

    def test_negative_chunk_id(self) -> None:
        """Test that negative chunk_id raises ValueError."""
        with pytest.raises(ValueError, match="chunk_id must be >= 0"):
            TextChunk(
                item_id="test",
                chunk_id=-1,
                text="test",
                kind="page",
                path="/test",
                version=1,
                ts=datetime.now(),
            )

    def test_optional_fields(self) -> None:
        """Test TextChunk with optional fields."""
        chunk = TextChunk(
            item_id="test",
            chunk_id=0,
            text="test",
            kind="page",
            path="/test",
            version=1,
            ts=datetime.now(),
            title="Test Title",
            lang="en",
        )

        assert chunk.title == "Test Title"
        assert chunk.lang == "en"


class TestEmbeddedChunk:
    """Test suite for EmbeddedChunk domain model."""

    def test_create_valid_embedded_chunk(self) -> None:
        """Test creating a valid EmbeddedChunk."""
        chunk = TextChunk(
            item_id="test",
            chunk_id=0,
            text="test",
            kind="page",
            path="/test",
            version=1,
            ts=datetime.now(),
        )

        vector = [0.1, 0.2, 0.3, 0.4]
        embedded = EmbeddedChunk(chunk=chunk, vector=vector)

        assert embedded.chunk == chunk
        assert embedded.vector == vector

    def test_empty_vector(self) -> None:
        """Test that empty vector raises ValueError."""
        chunk = TextChunk(
            item_id="test",
            chunk_id=0,
            text="test",
            kind="page",
            path="/test",
            version=1,
            ts=datetime.now(),
        )

        with pytest.raises(ValueError, match="vector cannot be empty"):
            EmbeddedChunk(chunk=chunk, vector=[])

    def test_invalid_vector_values(self) -> None:
        """Test that non-numeric vector values raise ValueError."""
        chunk = TextChunk(
            item_id="test",
            chunk_id=0,
            text="test",
            kind="page",
            path="/test",
            version=1,
            ts=datetime.now(),
        )

        with pytest.raises(ValueError, match="vector must contain only numbers"):
            EmbeddedChunk(chunk=chunk, vector=["a", "b", "c"])  # type: ignore
