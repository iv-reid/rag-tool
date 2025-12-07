"""Embedding Service using Sentence Transformers"""

import asyncio
from typing import List

from sentence_transformers import SentenceTransformer

from shared.logging_config import get_logger

logger = get_logger(__name__)


class EmbedderService:
    """
    Generates embeddings using Sentence Transformers.

    Supports any model from HuggingFace Sentence Transformers library.
    """

    def __init__(self, model_name: str):
        logger.info("loading_embedding_model", model=model_name)
        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_sentence_embedding_dimension()
        logger.info("embedding_model_loaded", model=model_name, dimension=self.dimension)

    def get_dimension(self) -> int:
        """Get embedding vector dimension"""
        return self.dimension

    async def embed(self, text: str) -> List[float]:
        """
        Generate embedding for text.

        Args:
            text: Input text

        Returns:
            Embedding vector as list of floats
        """
        # Sentence transformers encode returns numpy array
        embedding = await asyncio.to_thread(
            self.model.encode,
            text,
            convert_to_tensor=False,
        )
        return embedding.tolist()

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts (batched for efficiency).

        Args:
            texts: List of input texts

        Returns:
            List of embedding vectors
        """
        embeddings = await asyncio.to_thread(
            self.model.encode,
            texts,
            convert_to_tensor=False,
            show_progress_bar=False,
        )
        return [emb.tolist() for emb in embeddings]
