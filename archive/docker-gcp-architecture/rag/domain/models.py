"""Pure domain models with no I/O dependencies."""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ItemMetadata:
    """Item metadata value object."""

    item_id: str
    path: str
    kind: str
    lang: str | None = None
    title: str | None = None

    def __post_init__(self) -> None:
        """Validate invariants."""
        if not self.item_id:
            raise ValueError("item_id cannot be empty")
        if not self.path:
            raise ValueError("path cannot be empty")
        if not self.kind:
            raise ValueError("kind cannot be empty")


@dataclass(frozen=True)
class DocumentChunk:
    """A chunk of text from a document with metadata."""

    item_id: str
    chunk_id: int
    text: str
    metadata: ItemMetadata
    score: float = 0.0

    def __post_init__(self) -> None:
        """Validate invariants."""
        if not self.text.strip():
            raise ValueError("text cannot be empty")
        if self.chunk_id < 0:
            raise ValueError("chunk_id must be non-negative")
        if not 0.0 <= self.score <= 1.0:
            raise ValueError("score must be between 0 and 1")

    def with_score(self, score: float) -> "DocumentChunk":
        """Return a new chunk with updated score."""
        return DocumentChunk(
            item_id=self.item_id,
            chunk_id=self.chunk_id,
            text=self.text,
            metadata=self.metadata,
            score=score,
        )

    def citation(self) -> str:
        """Format citation as [item:chunk]."""
        return f"[{self.item_id}:{self.chunk_id}]"


@dataclass(frozen=True)
class Query:
    """Query value object with validation."""

    text: str
    kind: str | None = None
    lang: str | None = None
    top_k: int = 8
    client_id: str | None = None
    project_id: str | None = None

    def __post_init__(self) -> None:
        """Validate invariants."""
        if not self.text.strip():
            raise ValueError("query text cannot be empty")
        if self.top_k < 1:
            raise ValueError("top_k must be positive")
        if self.top_k > 100:
            raise ValueError("top_k cannot exceed 100")
        if self.client_id is not None and not self.client_id.strip():
            raise ValueError("client_id cannot be empty when provided")
        if self.project_id is not None and not self.project_id.strip():
            raise ValueError("project_id cannot be empty when provided")


@dataclass(frozen=True)
class Source:
    """Source reference for RAG answer."""

    id: str
    item_id: str
    chunk_id: int
    path: str
    title: str | None = None
    lang: str | None = None


@dataclass(frozen=True)
class RAGResponse:
    """RAG answer with sources."""

    answer: str
    sources: list[Source]
    query: Query

    def __post_init__(self) -> None:
        """Validate invariants."""
        if not self.answer.strip():
            raise ValueError("answer cannot be empty")
