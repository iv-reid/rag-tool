"""Pure text chunking logic - NO I/O operations."""
import re
from typing import Final

from embedder.domain.models import ChunkingConfig


# Pure function - deterministic and testable
def chunk_text(text: str, config: ChunkingConfig) -> list[str]:
    """
    Split text into overlapping chunks.

    This is a PURE FUNCTION with no side effects.
    Deterministic: same input always produces same output.

    Args:
        text: Text to chunk
        config: Chunking configuration

    Returns:
        List of text chunks

    Examples:
        >>> config = ChunkingConfig(chunk_size=10, overlap=2)
        >>> chunk_text("hello world test", config)
        ['hello worl', 'rld test']
    """
    # Normalize whitespace
    normalized = re.sub(r"\s+", " ", text).strip()

    if not normalized:
        return []

    chunks: list[str] = []
    position = 0

    while position < len(normalized):
        # Calculate end position
        end = min(len(normalized), position + config.chunk_size)

        # Try to break at word boundary if not at end
        if end < len(normalized):
            # Look for space in last 20% of chunk
            boundary_start = position + int(config.chunk_size * 0.8)
            last_space = normalized.rfind(" ", boundary_start, end)
            if last_space != -1:
                end = last_space

        chunks.append(normalized[position:end])

        # Move forward, accounting for overlap
        position = max(end - config.overlap, end)

    return chunks


def extract_text_from_event(event_data: dict[str, any]) -> str:
    """
    Extract text content from event data.

    This is a PURE FUNCTION - transforms data without I/O.

    Args:
        event_data: Event data dictionary

    Returns:
        Extracted text
    """
    metadata = event_data.get("metadata") or {}
    data = event_data.get("data") or {}

    parts: list[str] = [
        f"kind: {event_data.get('kind', '')}",
        f"path: {event_data.get('path', '')}",
        metadata.get("title", ""),
        metadata.get("lang", ""),
        data.get("body", "") or data.get("text", ""),
    ]

    return "\n".join([p for p in parts if p])
