"""RAG orchestrator - Coordinates retrieval and generation."""
import json
import logging
from dataclasses import asdict
from typing import AsyncGenerator, Any

from rag.domain.models import Query, RAGResponse, Source
from rag.services.generation_service import GenerationService
from rag.services.retrieval_service import RetrievalService

logger = logging.getLogger(__name__)


class RAGOrchestrator:
    """Orchestrator for RAG pipeline.

    This service implements the Facade pattern, coordinating
    retrieval and generation services to answer queries.
    """

    def __init__(
        self,
        retrieval_service: RetrievalService,
        generation_service: GenerationService,
        enable_reranking: bool = True,
    ) -> None:
        """Initialize RAG orchestrator.

        Args:
            retrieval_service: Document retrieval service
            generation_service: Answer generation service
            enable_reranking: Whether to rerank results by score
        """
        self._retrieval = retrieval_service
        self._generation = generation_service
        self._enable_reranking = enable_reranking

    async def ask(self, query: Query) -> RAGResponse:
        """Answer a query using RAG pipeline.

        Pipeline steps:
        1. Retrieve relevant documents (with ACL filtering)
        2. Optionally rerank by score
        3. Generate answer with context
        4. Format response with sources

        Args:
            query: User query

        Returns:
            RAG response with answer and sources
        """
        logger.info(f"Processing RAG query: '{query.text[:100]}'")

        # Step 1: Retrieve relevant documents
        chunks = await self._retrieval.retrieve(query, use_acl_filter=True)

        if not chunks:
            logger.warning("No relevant documents found for query")
            return RAGResponse(
                answer="I don't have enough information to answer that question.",
                sources=[],
                query=query,
            )

        # Step 2: Optionally rerank by score
        if self._enable_reranking:
            chunks = self._rerank(chunks)
            logger.info(f"Reranked {len(chunks)} chunks by score")

        # Step 3: Generate answer
        answer = await self._generation.generate(query, chunks)

        # Step 4: Format sources
        sources = [self._chunk_to_source(chunk) for chunk in chunks]

        response = RAGResponse(answer=answer, sources=sources, query=query)

        logger.info(
            f"RAG response generated with {len(sources)} sources"
        )
        return response

    async def ask_stream(self, query: Query) -> AsyncGenerator[str, None]:
        """Stream RAG response as newline-delimited JSON."""

        response = await self.ask(query)

        for token in response.answer.split():
            chunk = json.dumps({"type": "token", "content": f"{token} "})
            yield chunk

        sources_payload = {
            "type": "sources",
            "sources": [asdict(source) for source in response.sources],
        }
        yield json.dumps(sources_payload)

    async def draft_proposal(
        self, opportunity_name: str, client_id: str, similar_count: int = 5
    ) -> dict[str, Any]:
        """Generate a proposal draft using client-scoped context."""

        query = Query(
            text=f"Proposal inspiration: {opportunity_name}",
            kind="proposal",
            top_k=similar_count,
            client_id=client_id,
        )

        chunks = await self._retrieval.retrieve(query, use_acl_filter=True)
        if not chunks:
            return {
                "content": "No relevant proposals were found for this client.",
                "sources": [],
            }

        content = await self._generation.generate_proposal(opportunity_name, chunks)
        sources = [self._chunk_to_source(chunk) for chunk in chunks[: query.top_k]]

        return {
            "content": content.strip(),
            "sources": sources,
        }

    async def draft_status_report(
        self,
        project_name: str,
        project_id: str,
        client_id: str,
        period: str = "week",
    ) -> dict[str, Any]:
        """Generate a project status report scoped to the given project."""

        query = Query(
            text=f"Status report context for project {project_name}",
            kind="deliverable",
            top_k=10,
            client_id=client_id,
            project_id=project_id,
        )

        chunks = await self._retrieval.retrieve(query, use_acl_filter=True)
        if not chunks:
            return {
                "summary": f"No recent deliverables found for {project_name}.",
                "sources": [],
            }

        report = await self._generation.generate_status_report(
            project_name, period, chunks
        )
        sources = [self._chunk_to_source(chunk) for chunk in chunks[: query.top_k]]

        return {
            "report": report.strip(),
            "sources": sources,
        }

    def _rerank(self, chunks: list) -> list:
        """Rerank chunks by score (descending).

        Args:
            chunks: Document chunks with scores

        Returns:
            Reranked chunks
        """
        return sorted(chunks, key=lambda c: c.score, reverse=True)

    def _chunk_to_source(self, chunk: Any) -> Source:
        """Convert document chunk to source reference.

        Args:
            chunk: Document chunk

        Returns:
            Source reference
        """
        # Defensive null checks for metadata
        metadata = getattr(chunk, 'metadata', None)

        return Source(
            id=f"{chunk.item_id}:{chunk.chunk_id}",
            item_id=chunk.item_id,
            chunk_id=chunk.chunk_id,
            path=metadata.path if metadata else "unknown",
            title=metadata.title if metadata else None,
            lang=metadata.lang if metadata else None,
        )
