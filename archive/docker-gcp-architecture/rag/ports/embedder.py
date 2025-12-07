"""Embedder port - Abstract interface for text embedding."""
from typing import Protocol


class Embedder(Protocol):
    """Port for text embedding.

    Implementations must be adapter-specific (e.g., sentence-transformers, OpenAI).
    """

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed texts into vectors.

        Args:
            texts: List of text strings to embed

        Returns:
            List of embedding vectors
        """
        ...

    def embed_query(self, query: str) -> list[float]:
        """Embed a single query text.

        Args:
            query: Query text

        Returns:
            Query embedding vector
        """
        ...
