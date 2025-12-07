"""Sentence Transformer embedder adapter - implements Embedder port."""
import logging
from typing import Final

from sentence_transformers import SentenceTransformer

from embedder.ports.embedder import Embedder, EmbedderError

logger = logging.getLogger(__name__)


class SentenceTransformerEmbedder(Embedder):
    """
    Sentence-transformers implementation of Embedder port.

    This adapter wraps sentence-transformers library with our domain interface.
    Following Adapter pattern and Dependency Inversion Principle.
    """

    def __init__(self, model_name: str) -> None:
        """
        Initialize sentence-transformers model.

        Args:
            model_name: Name of the sentence-transformers model to load

        Raises:
            EmbedderError: On model loading failure
        """
        self._model_name: Final[str] = model_name

        try:
            logger.info(f"Loading sentence-transformers model: {model_name}")
            self._model = SentenceTransformer(model_name)
            self._dimension = self._model.get_sentence_embedding_dimension()
            logger.info(
                f"Model loaded successfully: {model_name}, dimension={self._dimension}"
            )
        except Exception as e:
            raise EmbedderError(f"Failed to load model {model_name}: {e}") from e

    def embed(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for texts using sentence-transformers.

        Args:
            texts: List of text strings to embed

        Returns:
            List of embedding vectors

        Raises:
            EmbedderError: On embedding generation failure
        """
        if not texts:
            return []

        try:
            # sentence-transformers returns numpy arrays, convert to lists
            embeddings = self._model.encode(texts, convert_to_numpy=True)
            return [emb.tolist() for emb in embeddings]
        except Exception as e:
            raise EmbedderError(f"Failed to generate embeddings: {e}") from e

    def get_dimension(self) -> int:
        """
        Get the dimensionality of embedding vectors.

        Returns:
            Dimension of embedding vectors
        """
        return self._dimension
