"""Core RAG Service Logic"""

import asyncio
from typing import Any, Dict, List, Optional

from sentence_transformers import SentenceTransformer

from shared.logging_config import get_logger
from services.rag_enhanced.config import Config
from services.rag_enhanced.llm_client import LLMClient
from services.rag_enhanced.prompts import PromptTemplates
from services.embedder_enhanced.qdrant_client import QdrantService

logger = get_logger(__name__)


class RAGService:
    """
    RAG (Retrieval-Augmented Generation) service.

    Provides AI-powered Q&A and document generation with client scoping.
    """

    def __init__(self, config: Config):
        """
        Initialize RAG service.

        Args:
            config: Service configuration
        """
        self.config = config
        self.prompts = PromptTemplates()

        # Initialize embedding model (same as embedder service)
        logger.info("loading_embedding_model", model=config.embedding_model)
        self.embedder = SentenceTransformer(config.embedding_model)

        # Initialize Qdrant client
        self.qdrant = QdrantService(config.qdrant_url)

        # Initialize LLM client
        self.llm = LLMClient(
            base_url=config.llm_base_url,
            model=config.llm_model,
            temperature=config.temperature,
        )

        logger.info("rag_service_initialized")

    async def ask(
        self,
        question: str,
        project_id: Optional[str] = None,
        client_id: Optional[str] = None,
        limit: int = 5,
    ) -> Dict[str, Any]:
        """
        Answer question using RAG.

        Args:
            question: User question
            project_id: Optional project scope filter
            client_id: Optional client scope filter
            limit: Max documents to retrieve

        Returns:
            Dict with answer, sources, and confidence
        """
        limit = max(1, min(limit, self.config.top_k))

        logger.info(
            "rag_ask",
            question=question[:100],
            project_id=project_id,
            client_id=client_id,
            limit=limit,
        )

        # Embed question
        query_vector = await asyncio.to_thread(
            self.embedder.encode,
            question,
            convert_to_tensor=False,
        )
        query_vector = query_vector.tolist() if hasattr(query_vector, "tolist") else list(query_vector)

        # Build metadata filters for privacy
        filters = {}
        if client_id:
            filters["client_id"] = str(client_id)
        if project_id:
            filters["project_id"] = str(project_id)

        # Search across all collections (proposals, deliverables, etc.)
        collections = ["proposals", "deliverables", "contracts", "case_studies"]
        all_sources = []

        for collection in collections:
            try:
                results = await self.qdrant.search(
                    collection_name=collection,
                    query_vector=query_vector,
                    limit=limit,
                    filters=filters,
                )
                all_sources.extend(results)
            except Exception as e:
                logger.warning(
                    "collection_search_failed",
                    collection=collection,
                    error=str(e),
                )

        # Sort by score and take top K
        all_sources.sort(key=lambda x: x["score"], reverse=True)
        top_sources = all_sources[:limit]

        if not top_sources:
            logger.warning("no_sources_found", question=question[:100])
            return {
                "answer": "I don't have enough information to answer that question.",
                "sources": [],
                "confidence": 0.0,
            }

        # Generate answer using LLM
        prompt = self.prompts.qa_prompt(question, top_sources)
        answer = await self.llm.generate(prompt)

        # Calculate confidence based on top score
        confidence = min(top_sources[0]["score"], 1.0) if top_sources else 0.0

        logger.info(
            "rag_ask_complete",
            source_count=len(top_sources),
            confidence=confidence,
        )

        return {
            "answer": answer.strip(),
            "sources": top_sources,
            "confidence": confidence,
        }

    async def draft_proposal(
        self,
        opportunity_id: str,
        client_id: str,
        similar_count: int = 3,
    ) -> Dict[str, Any]:
        """
        Draft proposal based on similar past proposals.

        Args:
            opportunity_id: Target opportunity ID
            similar_count: Number of similar proposals to retrieve

        Returns:
            Dict with content and sources
        """
        similar_count = max(1, min(similar_count, self.config.top_k))

        logger.info(
            "rag_draft_proposal",
            opportunity_id=opportunity_id,
            client_id=client_id,
            similar_count=similar_count,
        )

        # In production, we'd fetch opportunity details from Materialize
        # For now, use placeholder
        opportunity = {
            "id": opportunity_id,
            "name": "Digital Transformation Initiative",
            "description": "Client seeks to modernize legacy systems",
        }

        # Create search query from opportunity
        search_query = f"{opportunity['name']} {opportunity.get('description', '')}"
        query_vector = await asyncio.to_thread(
            self.embedder.encode,
            search_query,
            convert_to_tensor=False,
        )
        query_vector = query_vector.tolist() if hasattr(query_vector, "tolist") else list(query_vector)

        # Search for similar proposals
        filters = {"client_id": str(client_id)}

        similar_proposals = await self.qdrant.search(
            collection_name="proposals",
            query_vector=query_vector,
            limit=similar_count,
            filters=filters,
        )

        if not similar_proposals:
            logger.warning("no_similar_proposals_found", opportunity_id=opportunity_id)
            return {
                "content": "No similar proposals found to generate from for this client.",
                "sources": [],
            }

        # Generate proposal using LLM
        prompt = self.prompts.draft_proposal_prompt(opportunity, similar_proposals)
        content = await self.llm.generate(prompt, max_tokens=2000)

        logger.info(
            "rag_draft_proposal_complete",
            opportunity_id=opportunity_id,
            source_count=len(similar_proposals),
        )

        return {
            "content": content.strip(),
            "sources": similar_proposals,
        }

    async def draft_status_report(
        self,
        project_id: str,
        period: str = "week",
    ) -> Dict[str, Any]:
        """
        Draft status report for project.

        Args:
            project_id: Target project ID
            period: Reporting period (week/month/quarter)

        Returns:
            Dict with summary, accomplishments, risks, next_steps, sources
        """
        logger.info("rag_draft_status", project_id=project_id, period=period)

        # In production, we'd fetch project and deliverables from Materialize
        # For now, use placeholder
        project = {
            "id": project_id,
            "name": "E-commerce Platform Rebuild",
        }

        # Search for recent deliverables (scoped to this project)
        # Use a generic query to find project deliverables
        search_query = f"project {project_id} deliverables status"
        query_vector = await asyncio.to_thread(
            self.embedder.encode,
            search_query,
            convert_to_tensor=False,
        )
        query_vector = query_vector.tolist() if hasattr(query_vector, "tolist") else list(query_vector)

        limit = max(1, min(10, self.config.top_k))

        deliverables = await self.qdrant.search(
            collection_name="deliverables",
            query_vector=query_vector,
            limit=limit,
            filters={"project_id": str(project_id)},
        )

        if not deliverables:
            logger.warning("no_deliverables_found", project_id=project_id)
            return {
                "summary": f"No recent deliverables found for {period}.",
                "accomplishments": [],
                "risks": [],
                "next_steps": [],
                "sources": [],
            }

        # Generate status report using LLM
        prompt = self.prompts.draft_status_report_prompt(project, deliverables, period)
        llm_response = await self.llm.generate(prompt, max_tokens=1500)

        # Extract structured sections from LLM response
        structured = self.prompts.extract_structured_status(llm_response)

        logger.info(
            "rag_draft_status_complete",
            project_id=project_id,
            source_count=len(deliverables),
        )

        return {
            "summary": structured["summary"],
            "accomplishments": structured["accomplishments"],
            "risks": structured["risks"],
            "next_steps": structured["next_steps"],
            "sources": deliverables,
        }

    async def close(self):
        """Clean shutdown"""
        await self.llm.close()
