"""Sentence Transformer embedder adapter."""
from sentence_transformers import SentenceTransformer


class SentenceTransformerEmbedder:
    """Embedder adapter using sentence-transformers library.

    This adapter provides text embedding functionality using
    pre-trained sentence transformer models.
    """

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        """Initialize embedder with model.

        Args:
            model_name: Name of the sentence-transformer model
        """
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts.

        Args:
            texts: List of text strings

        Returns:
            List of embedding vectors
        """
        embeddings = self._model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()  # type: ignore

    def embed_query(self, query: str) -> list[float]:
        """Embed single query.

        Args:
            query: Query text

        Returns:
            Query embedding vector
        """
        embedding = self._model.encode([query], convert_to_numpy=True)
        return embedding[0].tolist()  # type: ignore
