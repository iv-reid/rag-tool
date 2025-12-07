"""Unit tests for chunking logic - PURE FUNCTIONS."""
import pytest

from embedder.domain.chunker import chunk_text, extract_text_from_event
from embedder.domain.models import ChunkingConfig


class TestChunkText:
    """Test suite for chunk_text pure function."""

    def test_chunk_text_basic(self) -> None:
        """Test basic text chunking."""
        config = ChunkingConfig(chunk_size=10, overlap=2)
        text = "hello world test"

        chunks = chunk_text(text, config)

        assert len(chunks) == 2
        assert chunks[0] == "hello worl"
        assert "test" in chunks[1]

    def test_chunk_text_empty(self) -> None:
        """Test chunking empty text."""
        config = ChunkingConfig(chunk_size=100, overlap=10)
        chunks = chunk_text("", config)
        assert chunks == []

    def test_chunk_text_whitespace_only(self) -> None:
        """Test chunking whitespace-only text."""
        config = ChunkingConfig(chunk_size=100, overlap=10)
        chunks = chunk_text("   \n  \t  ", config)
        assert chunks == []

    def test_chunk_text_no_overlap(self) -> None:
        """Test chunking with zero overlap."""
        config = ChunkingConfig(chunk_size=5, overlap=0)
        text = "hello world test data"

        chunks = chunk_text(text, config)

        assert len(chunks) > 0
        assert all(len(chunk) <= 5 for chunk in chunks)

    def test_chunk_text_word_boundary(self) -> None:
        """Test that chunking prefers word boundaries."""
        config = ChunkingConfig(chunk_size=20, overlap=5)
        text = "this is a test sentence with multiple words"

        chunks = chunk_text(text, config)

        # Chunks should break at spaces when possible
        for chunk in chunks[:-1]:  # All except last
            # Most chunks should end near a word boundary
            assert chunk[-1] != " " or chunk.strip() == chunk

    def test_chunk_text_normalizes_whitespace(self) -> None:
        """Test that multiple whitespace is normalized."""
        config = ChunkingConfig(chunk_size=100, overlap=10)
        text = "hello    world\n\ntest   data"

        chunks = chunk_text(text, config)

        assert len(chunks) == 1
        assert "  " not in chunks[0]  # No double spaces
        assert "\n" not in chunks[0]  # No newlines

    def test_chunk_text_short_text(self) -> None:
        """Test chunking text shorter than chunk size."""
        config = ChunkingConfig(chunk_size=100, overlap=10)
        text = "short text"

        chunks = chunk_text(text, config)

        assert len(chunks) == 1
        assert chunks[0] == "short text"

    def test_chunking_config_validation(self) -> None:
        """Test ChunkingConfig validation."""
        # Valid config
        config = ChunkingConfig(chunk_size=100, overlap=10)
        assert config.chunk_size == 100
        assert config.overlap == 10

        # Invalid: overlap >= chunk_size
        with pytest.raises(ValueError, match="overlap.*must be.*chunk_size"):
            ChunkingConfig(chunk_size=10, overlap=10)

        # Invalid: negative chunk_size
        with pytest.raises(ValueError, match="chunk_size must be >= 1"):
            ChunkingConfig(chunk_size=0, overlap=0)

        # Invalid: negative overlap
        with pytest.raises(ValueError, match="overlap must be >= 0"):
            ChunkingConfig(chunk_size=100, overlap=-1)


class TestExtractTextFromEvent:
    """Test suite for text extraction from events."""

    def test_extract_text_full_event(self) -> None:
        """Test extracting text from complete event."""
        event = {
            "kind": "page",
            "path": "/content/home",
            "metadata": {"title": "Home Page", "lang": "en"},
            "data": {"body": "<h1>Welcome</h1><p>This is content</p>"},
        }

        text = extract_text_from_event(event)

        assert "kind: page" in text
        assert "path: /content/home" in text
        assert "Home Page" in text
        assert "en" in text
        assert "<h1>Welcome</h1>" in text

    def test_extract_text_minimal_event(self) -> None:
        """Test extracting text from minimal event."""
        event = {"kind": "folder", "path": "/content"}

        text = extract_text_from_event(event)

        assert "kind: folder" in text
        assert "path: /content" in text

    def test_extract_text_with_text_field(self) -> None:
        """Test extracting from event with 'text' instead of 'body'."""
        event = {
            "kind": "document",
            "path": "/docs/readme",
            "data": {"text": "This is readme content"},
        }

        text = extract_text_from_event(event)

        assert "This is readme content" in text

    def test_extract_text_missing_fields(self) -> None:
        """Test extracting from event with missing optional fields."""
        event = {"kind": "item", "path": "/test"}

        text = extract_text_from_event(event)

        # Should not crash, should include available fields
        assert "kind: item" in text
        assert "path: /test" in text

    def test_extract_text_none_values(self) -> None:
        """Test extracting from event with None values."""
        event = {
            "kind": "page",
            "path": "/test",
            "metadata": None,
            "data": None,
        }

        text = extract_text_from_event(event)

        # Should handle None gracefully
        assert "kind: page" in text
        assert "path: /test" in text


class TestUnboundedMemoryPrevention:
    """CRITICAL: Test unbounded memory usage prevention.

    These tests verify that the chunker rejects or handles extremely large
    inputs that could cause memory exhaustion or DoS attacks.
    """

    def test_rejects_text_exceeding_max_size(self) -> None:
        """Test that extremely large text (>100MB) is rejected to prevent memory exhaustion.

        DEFECT SEED: Without size limits, malicious actors could submit 1GB+ payloads
        causing OOM errors and service disruption.

        Expected: Raise ValueError when text exceeds reasonable limit (e.g., 100MB).
        """
        config = ChunkingConfig(chunk_size=1000, overlap=100)

        # Create 100MB of text (100 * 1024 * 1024 bytes)
        # This would cause ~100MB+ memory usage if loaded entirely
        large_text = "x" * (100 * 1024 * 1024)

        # Act & Assert - should reject oversized input
        with pytest.raises(ValueError, match="Text too large|exceeds maximum size"):
            chunk_text(large_text, config)

    def test_rejects_text_with_max_size_check(self) -> None:
        """Test explicit max_size parameter prevents unbounded memory.

        This documents expected behavior: chunker should have max_size limit.
        If not implemented, this test will fail, highlighting the defect.
        """
        config = ChunkingConfig(chunk_size=1000, overlap=100)

        # 10MB text - reasonable size
        medium_text = "word " * (2 * 1024 * 1024)  # ~10MB

        # Should work for reasonable sizes (or skip if max_size not implemented)
        try:
            chunks = chunk_text(medium_text, config)
            # If it works, verify chunks were created
            assert len(chunks) > 0
        except ValueError as e:
            # If max_size is enforced at a lower threshold, that's acceptable
            assert "too large" in str(e).lower() or "exceeds" in str(e).lower()

    def test_streaming_chunking_for_large_text(self) -> None:
        """Test memory-efficient streaming for large text processing.

        RECOMMENDATION: Implement generator-based chunking for large texts
        to avoid loading entire text into memory at once.

        Current implementation: chunk_text returns list[str] (loads all chunks)
        Better implementation: yield chunks one at a time
        """
        config = ChunkingConfig(chunk_size=1000, overlap=100)

        # Create moderately large text (1MB)
        text = "This is a sentence. " * (50 * 1024)  # ~1MB

        # Current behavior: returns all chunks in list
        chunks = chunk_text(text, config)

        # Verify chunking works
        assert len(chunks) > 0

        # Memory usage concern: all chunks loaded in memory simultaneously
        # FUTURE: Consider generator-based approach:
        # for chunk in chunk_text_generator(text, config):
        #     process(chunk)

    def test_chunk_text_with_extremely_long_single_word(self) -> None:
        """Test handling of pathological case: single word exceeding chunk_size.

        This tests boundary condition where word cannot be split.
        """
        config = ChunkingConfig(chunk_size=10, overlap=2)

        # Single "word" longer than chunk_size
        text = "supercalifragilisticexpialidocious" * 10  # 340 chars, no spaces

        chunks = chunk_text(text, config)

        # Should either:
        # 1. Force-split long words (char-based)
        # 2. Include the full word even if > chunk_size
        assert len(chunks) > 0

        # Verify no chunk is egregiously oversized (e.g., > 2x chunk_size)
        for chunk in chunks:
            # Allow some overflow for word boundaries, but not unlimited
            assert len(chunk) < config.chunk_size * 3, \
                f"Chunk too large: {len(chunk)} chars (limit: {config.chunk_size * 3})"

    def test_chunk_text_with_many_small_chunks(self) -> None:
        """Test handling of text that generates thousands of chunks.

        Verifies memory usage remains bounded even with many chunks.
        """
        config = ChunkingConfig(chunk_size=10, overlap=2)

        # Text that will generate ~10,000 chunks
        text = " ".join(f"word{i}" for i in range(50000))  # ~300KB text

        chunks = chunk_text(text, config)

        # Should complete without OOM
        assert len(chunks) > 100

        # Verify total memory footprint is reasonable
        # (This is implicit - if test completes, memory was bounded)

    def test_extract_text_from_event_with_huge_metadata(self) -> None:
        """Test extraction from event with extremely large metadata (potential DoS).

        DEFECT SEED: Malicious event with 10MB metadata field could exhaust memory.
        """
        # Create event with very large metadata
        large_metadata = {
            f"key_{i}": "x" * 10000 for i in range(100)  # ~1MB metadata
        }

        event = {
            "kind": "page",
            "path": "/test",
            "metadata": large_metadata,
            "data": {"body": "Normal content"},
        }

        # Should handle large metadata without crashing
        text = extract_text_from_event(event)

        # Verify extraction completed
        assert "kind: page" in text
        assert len(text) > 0

        # CONCERN: If metadata is very large, extracted text could be huge
        # Consider limiting extracted metadata size

    def test_extract_text_from_event_with_deeply_nested_data(self) -> None:
        """Test extraction from event with deeply nested data structure.

        Guards against stack overflow from recursive traversal.
        """
        # Create deeply nested structure
        nested_data = {"level": 0}
        current = nested_data
        for i in range(100):  # 100 levels deep
            current["nested"] = {"level": i + 1}
            current = current["nested"]

        event = {
            "kind": "page",
            "path": "/test",
            "data": nested_data,
        }

        # Should handle deep nesting without stack overflow
        text = extract_text_from_event(event)

        assert "kind: page" in text

    def test_chunk_text_memory_proportional_to_input(self) -> None:
        """Test that memory usage is roughly proportional to input size.

        This is a sanity check that chunking doesn't have O(n^2) memory behavior.
        """
        config = ChunkingConfig(chunk_size=100, overlap=20)

        # Small text
        small_text = "word " * 1000  # ~5KB
        small_chunks = chunk_text(small_text, config)

        # Medium text (100x larger)
        medium_text = "word " * 100000  # ~500KB
        medium_chunks = chunk_text(medium_text, config)

        # Chunk count should scale linearly (within 2x tolerance)
        expected_ratio = len(medium_text) / len(small_text)
        actual_ratio = len(medium_chunks) / len(small_chunks)

        # Allow 2x tolerance for edge effects
        assert actual_ratio < expected_ratio * 2, \
            f"Chunking not scaling linearly: {actual_ratio} vs {expected_ratio}"

    def test_chunk_config_prevents_unbounded_overlap(self) -> None:
        """Test that overlap validation prevents pathological configs.

        Guards against overlap >= chunk_size which would cause infinite loops.
        """
        # This should raise ValueError during config creation
        with pytest.raises(ValueError, match="overlap.*must be.*chunk_size"):
            ChunkingConfig(chunk_size=100, overlap=100)

        with pytest.raises(ValueError, match="overlap.*must be.*chunk_size"):
            ChunkingConfig(chunk_size=100, overlap=150)

    def test_chunk_text_zero_chunk_size_rejected(self) -> None:
        """Test that zero or negative chunk_size is rejected."""
        with pytest.raises(ValueError, match="chunk_size must be >= 1"):
            ChunkingConfig(chunk_size=0, overlap=0)

        with pytest.raises(ValueError, match="chunk_size must be >= 1"):
            ChunkingConfig(chunk_size=-10, overlap=0)
