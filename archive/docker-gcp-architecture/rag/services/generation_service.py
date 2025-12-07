"""Generation service - Handles prompt composition and LLM interaction."""
import logging

from rag.domain.models import DocumentChunk, Query
from rag.ports.llm_client import LLMClient

logger = logging.getLogger(__name__)


class GenerationService:
    """Service for generating answers from context.

    This service composes prompts with context and citations,
    then calls the LLM to generate grounded answers.
    """

    SYSTEM_PROMPT = """You are a helpful assistant. Answer strictly from the provided CONTEXT.
If the answer is not in the context, say you don't know.
Always cite sources using the format [item_id:chunk_id].
Be concise, accurate, and professional."""

    PROPOSAL_SYSTEM_PROMPT = """You are an expert proposal writer at a digital agency.
Use the provided context to craft a compelling, client-ready proposal summary.
Do not invent information that is not present in the context."""

    STATUS_SYSTEM_PROMPT = """You are a project manager preparing a status report.
Summarize progress based strictly on the provided context. Be transparent about risks."""

    def __init__(self, llm_client: LLMClient) -> None:
        """Initialize generation service.

        Args:
            llm_client: LLM client adapter
        """
        self._llm_client = llm_client

    async def generate(
        self, query: Query, context_chunks: list[DocumentChunk]
    ) -> str:
        """Generate answer from context.

        Args:
            query: User query
            context_chunks: Retrieved context chunks

        Returns:
            Generated answer with citations
        """
        logger.info(
            f"Generating answer for query with {len(context_chunks)} context chunks"
        )

        # Compose prompt with context
        prompt = self._compose_prompt(query.text, context_chunks)

        # Generate with LLM
        answer = await self._llm_client.generate(
            prompt=prompt, system_prompt=self.SYSTEM_PROMPT, timeout=120.0
        )

        logger.info(f"Generated answer: {len(answer)} characters")
        return answer

    def _compose_prompt(self, query_text: str, chunks: list[DocumentChunk]) -> str:
        """Compose prompt with context and citations.

        Args:
            query_text: Query text
            chunks: Context chunks

        Returns:
            Formatted prompt
        """
        # Build context with citations
        context_parts = []
        for chunk in chunks:
            citation = chunk.citation()
            title = chunk.metadata.title or "Untitled"
            path = chunk.metadata.path

            context_parts.append(
                f"{citation} [{title}] ({path})\n{chunk.text}"
            )

        context = "\n\n---\n\n".join(context_parts)

        # Compose final prompt
        prompt = f"""CONTEXT:
{context}

QUESTION:
{query_text}

INSTRUCTIONS:
Answer the question based solely on the provided context.
Cite sources using the [item_id:chunk_id] format shown in the context.
If the context doesn't contain enough information, say so clearly.
"""

        return prompt

    async def generate_proposal(
        self, opportunity_name: str, context_chunks: list[DocumentChunk]
    ) -> str:
        """Generate a proposal draft from context."""

        prompt = self._compose_proposal_prompt(opportunity_name, context_chunks)
        return await self._llm_client.generate(
            prompt=prompt,
            system_prompt=self.PROPOSAL_SYSTEM_PROMPT,
            timeout=180.0,
        )

    async def generate_status_report(
        self, project_name: str, period: str, context_chunks: list[DocumentChunk]
    ) -> str:
        """Generate a status report for a project."""

        prompt = self._compose_status_prompt(project_name, period, context_chunks)
        return await self._llm_client.generate(
            prompt=prompt,
            system_prompt=self.STATUS_SYSTEM_PROMPT,
            timeout=150.0,
        )

    def _compose_proposal_prompt(
        self, opportunity_name: str, chunks: list[DocumentChunk]
    ) -> str:
        context_sections = []
        for chunk in chunks:
            context_sections.append(
                f"[{chunk.item_id}:{chunk.chunk_id}] {chunk.metadata.title or 'Untitled'}\n{chunk.text}"
            )

        context = "\n\n---\n\n".join(context_sections)

        return f"""Opportunity: {opportunity_name}

Reference Materials:
{context}

TASK:
Draft a concise proposal overview tailored to the opportunity.
Include sections: Executive Summary, Goals, Approach, Timeline, Next Steps.
Ground every section in the reference materials.
"""

    def _compose_status_prompt(
        self, project_name: str, period: str, chunks: list[DocumentChunk]
    ) -> str:
        highlights = []
        for chunk in chunks:
            highlights.append(
                f"[{chunk.item_id}:{chunk.chunk_id}] {chunk.metadata.title or 'Deliverable'}\n{chunk.text}"
            )

        context = "\n\n".join(highlights)

        return f"""Project: {project_name}
Reporting period: {period}

Deliverable Context:
{context}

TASK:
Produce a status report with sections: Summary, Accomplishments, Risks, Next Steps.
Stay faithful to the context and list citations inline.
"""
