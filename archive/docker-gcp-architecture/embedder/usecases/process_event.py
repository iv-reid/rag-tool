"""Process event use case - orchestrates domain logic with ports."""
import logging
from typing import Any

from embedder.domain.models import ItemEvent, TextChunk, EmbeddedChunk, ChunkingConfig
from embedder.domain.chunker import chunk_text, extract_text_from_event
from embedder.ports.embedder import Embedder
from embedder.ports.vector_store import VectorStore
from embedder.ports.dlq_producer import DLQProducer
from embedder.usecases.retry import exponential_backoff_retry

logger = logging.getLogger(__name__)


class ProcessEventUseCase:
    """
    Use case for processing item events into vector embeddings.

    This orchestrates domain logic (chunking, text extraction) with
    infrastructure concerns (embedding, vector storage) via ports.

    Following Single Responsibility Principle and Dependency Inversion.
    """

    def __init__(
        self,
        embedder: Embedder,
        vector_store: VectorStore,
        dlq_producer: DLQProducer,
        chunking_config: ChunkingConfig,
        collection_name: str = "item_chunks",
    ) -> None:
        """
        Initialize use case with dependencies.

        Args:
            embedder: Embedder port implementation
            vector_store: VectorStore port implementation
            dlq_producer: DLQProducer port implementation
            chunking_config: Chunking configuration
            collection_name: Target vector collection name
        """
        self._embedder = embedder
        self._vector_store = vector_store
        self._dlq_producer = dlq_producer
        self._chunking_config = chunking_config
        self._collection_name = collection_name

    def execute(self, event: ItemEvent, raw_event: dict[str, Any]) -> None:
        """
        Process a single event: extract text, chunk, embed, store.

        This method orchestrates the entire pipeline using domain logic
        and infrastructure adapters.

        Args:
            event: Parsed domain event
            raw_event: Original event data (for DLQ if needed)

        Raises:
            Exception: On unrecoverable errors (after retries exhausted)
        """
        # Skip deletion events
        if event.event_type == "ItemDeleted":
            logger.info(f"Deleting chunks for item {event.id}")
            self._delete_item_chunks(event.id)
            return

        # Skip non-create/update events
        if event.event_type not in {"ItemCreated", "ItemUpdated"}:
            logger.debug(f"Skipping event type: {event.event_type}")
            return

        try:
            # DOMAIN LOGIC: Extract text (pure function)
            full_text = extract_text_from_event(raw_event)

            if not full_text.strip():
                logger.debug(f"No text to process for item {event.id}")
                return

            # DOMAIN LOGIC: Chunk text (pure function)
            text_chunks = chunk_text(full_text, self._chunking_config)

            if not text_chunks:
                logger.debug(f"No chunks generated for item {event.id}")
                return

            # Create domain chunk models
            chunks = self._create_chunk_models(event, text_chunks, raw_event)

            # INFRASTRUCTURE: Generate embeddings with retry
            embedded_chunks = self._embed_chunks(chunks)

            # INFRASTRUCTURE: Upsert to vector store with retry
            self._upsert_chunks(embedded_chunks)

            logger.info(
                f"Processed event: item_id={event.id}, chunks={len(chunks)}, version={event.version}"
            )

        except Exception as e:
            logger.error(f"Failed to process event for item {event.id}: {e}")
            self._send_to_dlq(raw_event, str(e))
            raise

    def _create_chunk_models(
        self, event: ItemEvent, text_chunks: list[str], raw_event: dict[str, Any]
    ) -> list[TextChunk]:
        """
        Create TextChunk domain models from text chunks.

        Args:
            event: Original event
            text_chunks: List of text strings
            raw_event: Raw event data for metadata extraction

        Returns:
            List of TextChunk models
        """
        metadata = event.metadata or {}
        chunks: list[TextChunk] = []

        for idx, text in enumerate(text_chunks):
            chunk = TextChunk(
                item_id=event.id,
                chunk_id=idx,
                text=text,
                kind=event.kind,
                path=event.path,
                version=event.version,
                ts=event.ts,
                title=metadata.get("title"),
                lang=metadata.get("lang"),
            )
            chunks.append(chunk)

        return chunks

    @exponential_backoff_retry(max_retries=3, initial_delay=1.0)
    def _embed_chunks(self, chunks: list[TextChunk]) -> list[EmbeddedChunk]:
        """
        Generate embeddings for chunks with retry.

        Args:
            chunks: List of text chunks

        Returns:
            List of embedded chunks

        Raises:
            EmbedderError: On embedding failure (after retries)
        """
        texts = [chunk.text for chunk in chunks]
        vectors = self._embedder.embed(texts)

        embedded_chunks: list[EmbeddedChunk] = []
        for chunk, vector in zip(chunks, vectors):
            embedded_chunks.append(EmbeddedChunk(chunk=chunk, vector=vector))

        return embedded_chunks

    @exponential_backoff_retry(max_retries=3, initial_delay=1.0)
    def _upsert_chunks(self, embedded_chunks: list[EmbeddedChunk]) -> None:
        """
        Upsert chunks to vector store with retry.

        Args:
            embedded_chunks: List of embedded chunks

        Raises:
            VectorStoreError: On upsert failure (after retries)
        """
        self._vector_store.upsert_chunks(self._collection_name, embedded_chunks)

    @exponential_backoff_retry(max_retries=2, initial_delay=0.5)
    def _delete_item_chunks(self, item_id: str) -> None:
        """
        Delete all chunks for an item with retry.

        Args:
            item_id: Item ID to delete

        Raises:
            VectorStoreError: On deletion failure (after retries)
        """
        self._vector_store.delete_chunks_by_item(self._collection_name, item_id)

    def _send_to_dlq(self, event: dict[str, Any], error: str) -> None:
        """
        Send failed event to DLQ.

        Args:
            event: Original event data
            error: Error message
        """
        try:
            self._dlq_producer.send(event, error, retry_count=3)
        except Exception as e:
            logger.error(f"Failed to send event to DLQ: {e}")
