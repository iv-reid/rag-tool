"""
RAG API Client

Client for the Agency OS RAG API (AI-powered operations).
"""

import json
from typing import Any, AsyncIterator, Dict, List, Optional

from libs.clients.base import BaseClient, ClientConfig


class RAGAPIClient(BaseClient):
    """
    Client for RAG API operations.

    Example:
        client = RAGAPIClient(ClientConfig(base_url="http://localhost:9000"))
        answer = await client.ask(question="What's the project status?", project_id="proj_123")
        proposal = await client.draft_proposal(opportunity_id="opp_456")
    """

    def __init__(self, config: ClientConfig) -> None:
        super().__init__(config)

    async def ask(
        self,
        question: str,
        project_id: Optional[str] = None,
        client_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ask AI a question (scoped to project or client).

        Returns:
            {
                "answer": str,
                "sources": [{"id": str, "title": str, "score": float}, ...],
                "confidence": float
            }
        """
        return await self.post(
            "/rag/ask",
            json={
                "question": question,
                "project_id": project_id,
                "client_id": client_id,
            },
            correlation_id=correlation_id,
        )

    async def ask_streaming(
        self,
        question: str,
        project_id: Optional[str] = None,
        client_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Ask AI a question with streaming response.

        Yields:
            Chunks of the answer as they are generated
        """
        payload = {
            "question": question,
            "project_id": project_id,
            "client_id": client_id,
        }

        async for chunk in self.stream(
            "POST",
            "/rag/ask/stream",
            json=payload,
            correlation_id=correlation_id,
        ):
            text = chunk.strip()
            if not text:
                continue

            if text == "[DONE]":
                yield {"type": "done"}
                break

            try:
                yield json.loads(text)
            except json.JSONDecodeError:
                yield {"type": "message", "content": text}

    async def draft_proposal(
        self,
        opportunity_id: str,
        similar_count: int = 5,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Draft proposal based on similar opportunities.

        Returns:
            {
                "title": str,
                "content": str,
                "pricing": {...},
                "sources": [...]
            }
        """
        return await self.post(
            "/rag/draft/proposal",
            json={
                "opportunity_id": opportunity_id,
                "similar_count": similar_count,
            },
            correlation_id=correlation_id,
        )

    async def draft_status_report(
        self,
        project_id: str,
        period: str = "week",
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Draft status report for project.

        Returns:
            {
                "summary": str,
                "accomplishments": List[str],
                "risks": List[str],
                "next_steps": List[str],
                "sources": [...]
            }
        """
        return await self.post(
            "/rag/draft/status",
            json={
                "project_id": project_id,
                "period": period,
            },
            correlation_id=correlation_id,
        )

    async def search_documents(
        self,
        query: str,
        project_id: Optional[str] = None,
        client_id: Optional[str] = None,
        doc_types: Optional[List[str]] = None,
        limit: int = 10,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Semantic search across documents.

        Returns:
            [
                {
                    "id": str,
                    "title": str,
                    "doc_type": str,
                    "chunk_text": str,
                    "score": float,
                    "metadata": {...}
                },
                ...
            ]
        """
        response = await self.post(
            "/rag/search",
            json={
                "query": query,
                "project_id": project_id,
                "client_id": client_id,
                "doc_types": doc_types,
                "limit": limit,
            },
            correlation_id=correlation_id,
        )
        return response.get("results", [])
