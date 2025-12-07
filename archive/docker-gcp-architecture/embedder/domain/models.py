"""Domain models - Pure data structures with no external dependencies."""
from dataclasses import dataclass, field
from typing import Any
from datetime import datetime


@dataclass(frozen=True)
class ItemEvent:
    """Immutable domain model for item events."""

    event_type: str
    id: str
    path: str
    kind: str
    version: int
    ts: datetime
    parent_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    data: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate domain invariants."""
        if self.event_type not in {"ItemCreated", "ItemUpdated", "ItemDeleted"}:
            raise ValueError(f"Invalid event_type: {self.event_type}")
        if not self.id:
            raise ValueError("id cannot be empty")
        if self.version < 1:
            raise ValueError(f"version must be >= 1, got {self.version}")


@dataclass(frozen=True)
class TextChunk:
    """Immutable chunk of text with metadata."""

    item_id: str
    chunk_id: int
    text: str
    kind: str
    path: str
    version: int
    ts: datetime
    title: str | None = None
    lang: str | None = None

    def __post_init__(self) -> None:
        """Validate domain invariants."""
        if not self.text.strip():
            raise ValueError("text cannot be empty")
        if self.chunk_id < 0:
            raise ValueError(f"chunk_id must be >= 0, got {self.chunk_id}")


@dataclass(frozen=True)
class EmbeddedChunk:
    """Chunk with its vector embedding."""

    chunk: TextChunk
    vector: list[float]

    def __post_init__(self) -> None:
        """Validate embedding."""
        if not self.vector:
            raise ValueError("vector cannot be empty")
        if not all(isinstance(x, (int, float)) for x in self.vector):
            raise ValueError("vector must contain only numbers")


@dataclass(frozen=True)
class ChunkingConfig:
    """Configuration for text chunking strategy."""

    chunk_size: int = 800
    overlap: int = 100

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.chunk_size < 1:
            raise ValueError(f"chunk_size must be >= 1, got {self.chunk_size}")
        if self.overlap < 0:
            raise ValueError(f"overlap must be >= 0, got {self.overlap}")
        if self.overlap >= self.chunk_size:
            raise ValueError(f"overlap ({self.overlap}) must be < chunk_size ({self.chunk_size})")
