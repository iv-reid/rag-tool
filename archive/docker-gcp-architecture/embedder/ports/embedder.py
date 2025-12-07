"""Embedder port - abstract interface for generating text embeddings."""
from abc import ABC, abstractmethod


class Embedder(ABC):
    """
    Abstract port for generating vector embeddings from text.

    This interface isolates domain logic from sentence-transformers details.
    Following Dependency Inversion Principle (DIP).
    """

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of text strings to embed

        Returns:
            List of embedding vectors

        Raises:
            EmbedderError: On embedding generation failure
        """
        ...

    @abstractmethod
    def get_dimension(self) -> int:
        """
        Get the dimensionality of embedding vectors.

        Returns:
            Dimension of embedding vectors
        """
        ...


class EmbedderError(Exception):
    """Base exception for embedder errors."""

    pass
