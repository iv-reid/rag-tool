"""
RAG Service with MCP Tool Calling Integration.

Enhanced RAG that combines vector search with external tool access.
Enables LLMs to answer questions using both retrieved context and live tool execution.
"""

import logging
from typing import Any, AsyncIterator, Optional

from libs.gcp_adapters.mcp_client import MCPToolRegistry
from libs.gcp_adapters.vertex_llm_with_tools import VertexLLMWithTools
from libs.gcp_adapters.vertex_vector_search import VertexVectorSearch
from services.rag_enhanced.mcp_config import (
    get_mcp_servers_config,
    get_system_prompt_with_tools,
)

logger = logging.getLogger(__name__)


class RAGWithTools:
    """
    RAG service with MCP tool calling support.

    Combines:
    1. Vector search for document retrieval
    2. LLM generation with tool calling
    3. External tool execution via MCP
    """

    def __init__(
        self,
        project_id: str,
        location: str = "us-central1",
        vector_search: Optional[VertexVectorSearch] = None,
        embedding_model: Optional[Any] = None,
        enable_tools: bool = True,
    ):
        """
        Initialize RAG with tools.

        Args:
            project_id: GCP project ID
            location: GCP region
            vector_search: Vertex Vector Search client
            embedding_model: Embedding model for queries
            enable_tools: Whether to enable MCP tools
        """
        self.project_id = project_id
        self.location = location
        self.vector_search = vector_search
        self.embedding_model = embedding_model

        # Initialize MCP tool registry
        self.tool_registry: Optional[MCPToolRegistry] = None
        if enable_tools:
            self.tool_registry = MCPToolRegistry()

        # Initialize LLM with tools
        self.llm = VertexLLMWithTools(
            project_id=project_id,
            location=location,
            model_name="gemini-1.5-flash",
            tool_registry=self.tool_registry,
        )

        logger.info(
            "RAGWithTools initialized",
            extra={
                "project_id": project_id,
                "tools_enabled": enable_tools
            }
        )

    async def initialize_tools(self) -> None:
        """Initialize MCP servers and load tools."""
        if not self.tool_registry:
            return

        servers = get_mcp_servers_config()
        for server_config in servers:
            try:
                await self.tool_registry.add_server(server_config)
                logger.info(f"MCP server initialized: {server_config['name']}")
            except Exception as e:
                logger.error(
                    f"Failed to initialize MCP server: {server_config['name']}",
                    extra={"error": str(e)}
                )

    async def query(
        self,
        question: str,
        account_id: str,
        top_k: int = 5,
        use_tools: bool = True,
        privacy_level: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Answer question using RAG + tools.

        Process:
        1. Generate query embedding
        2. Search vector database for relevant documents
        3. Build context from retrieved documents
        4. Generate answer using LLM with tool calling
        5. Return answer with sources and tool calls

        Args:
            question: User question
            account_id: Account ID for privacy filtering
            top_k: Number of documents to retrieve
            use_tools: Whether to enable tool calling
            privacy_level: Privacy level filter

        Returns:
            {
                "answer": "Generated answer",
                "sources": [list of source documents],
                "tool_calls": [list of tools used],
                "iterations": number of tool calling iterations
            }
        """
        try:
            # Step 1: Retrieve relevant documents from vector search
            context_docs = []
            if self.vector_search and self.embedding_model:
                # Generate query embedding
                query_embedding = await self._embed_query(question)

                # Search vector database
                search_results = await self.vector_search.search(
                    query_embedding=query_embedding,
                    account_id=account_id,
                    top_k=top_k,
                    privacy_level=privacy_level,
                )

                # Extract context from results
                context_docs = [
                    {
                        "id": result["id"],
                        "score": result["score"],
                        "content": result.get("content", "")
                    }
                    for result in search_results
                ]

                logger.info(
                    f"Retrieved {len(context_docs)} documents",
                    extra={"account_id": account_id, "top_k": top_k}
                )

            # Step 2: Build context string
            context = self._build_context(context_docs)

            # Step 3: Add tool usage instructions to context
            if use_tools and self.tool_registry:
                system_prompt = get_system_prompt_with_tools()
                context = f"{system_prompt}\n\n{context}" if context else system_prompt

            # Step 4: Generate answer with tool calling
            if use_tools and self.tool_registry:
                generation_result = await self.llm.generate_with_tools(
                    prompt=question,
                    context=context,
                )

                answer = generation_result["response"]
                tool_calls = generation_result["tool_calls"]
                iterations = generation_result["iterations"]
            else:
                # Standard generation without tools
                from libs.gcp_adapters.vertex_llm import VertexLLM
                simple_llm = VertexLLM(
                    project_id=self.project_id,
                    location=self.location
                )

                answer = await simple_llm.generate(prompt=question, context=context)
                tool_calls = []
                iterations = 0

            return {
                "answer": answer,
                "sources": context_docs,
                "tool_calls": tool_calls,
                "iterations": iterations,
                "account_id": account_id,
            }

        except Exception as e:
            logger.error(
                "RAG query failed",
                extra={"error": str(e), "question": question}
            )
            raise

    async def query_stream(
        self,
        question: str,
        account_id: str,
        top_k: int = 5,
        use_tools: bool = True,
    ) -> AsyncIterator[dict]:
        """
        Stream answer generation with tool calling.

        Yields events:
        - {"type": "sources", "sources": [...]}
        - {"type": "text", "content": "chunk"}
        - {"type": "tool_call", "tool": "name", "args": {}}
        - {"type": "tool_result", "tool": "name", "result": {}}
        - {"type": "done", "answer": "final"}

        Args:
            question: User question
            account_id: Account ID
            top_k: Number of documents to retrieve
            use_tools: Whether to enable tools

        Yields:
            Event dictionaries
        """
        # Retrieve documents
        context_docs = []
        if self.vector_search and self.embedding_model:
            query_embedding = await self._embed_query(question)
            search_results = await self.vector_search.search(
                query_embedding=query_embedding,
                account_id=account_id,
                top_k=top_k,
            )

            context_docs = [
                {"id": r["id"], "score": r["score"], "content": r.get("content", "")}
                for r in search_results
            ]

        # Yield sources first
        yield {
            "type": "sources",
            "sources": context_docs
        }

        # Build context
        context = self._build_context(context_docs)
        if use_tools and self.tool_registry:
            system_prompt = get_system_prompt_with_tools()
            context = f"{system_prompt}\n\n{context}" if context else system_prompt

        # Stream generation with tools
        if use_tools and self.tool_registry:
            async for event in self.llm.generate_stream_with_tools(
                prompt=question,
                context=context,
            ):
                yield event
        else:
            # Simple streaming without tools
            from libs.gcp_adapters.vertex_llm import VertexLLM
            simple_llm = VertexLLM(
                project_id=self.project_id,
                location=self.location
            )

            async for chunk in simple_llm.generate_stream(
                prompt=question,
                context=context
            ):
                yield {
                    "type": "text",
                    "content": chunk
                }

    def _build_context(self, documents: list[dict]) -> str:
        """Build context string from retrieved documents."""
        if not documents:
            return ""

        context_parts = []
        for i, doc in enumerate(documents, 1):
            context_parts.append(
                f"Document {i} (relevance: {doc['score']:.2f}):\n{doc['content']}"
            )

        return "\n\n".join(context_parts)

    async def _embed_query(self, query: str) -> list[float]:
        """Generate embedding for query."""
        if not self.embedding_model:
            raise ValueError("Embedding model not configured")

        # Assuming sentence-transformers model
        embedding = self.embedding_model.encode(query)
        return embedding.tolist()

    async def cleanup(self) -> None:
        """Cleanup resources."""
        if self.tool_registry:
            await self.tool_registry.cleanup()

        logger.info("RAGWithTools cleanup complete")
