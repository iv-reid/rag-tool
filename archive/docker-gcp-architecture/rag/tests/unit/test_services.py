"""Unit tests for service layer."""
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

from rag.domain.models import DocumentChunk, ItemMetadata, Query
from rag.services.generation_service import GenerationService
from rag.services.rag_orchestrator import RAGOrchestrator
from rag.services.retrieval_service import RetrievalService


class TestRetrievalService:
    """Test RetrievalService."""

    @pytest.fixture
    def mock_vector_store(self) -> Mock:
        """Create mock vector store."""
        return Mock()

    @pytest.fixture
    def mock_repository(self) -> Mock:
        """Create mock repository."""
        return Mock()

    @pytest.fixture
    def mock_embedder(self) -> Mock:
        """Create mock embedder."""
        mock = Mock()
        mock.embed_query.return_value = [0.1] * 384
        return mock

    @pytest.fixture
    def service(
        self,
        mock_vector_store: Mock,
        mock_repository: Mock,
        mock_embedder: Mock,
    ) -> RetrievalService:
        """Create retrieval service."""
        return RetrievalService(
            vector_store=mock_vector_store,
            repository=mock_repository,
            embedder=mock_embedder,
        )

    @pytest.mark.asyncio
    async def test_retrieve_with_acl_filter(
        self,
        service: RetrievalService,
        mock_vector_store: Mock,
        mock_repository: Mock,
        mock_embedder: Mock,
    ) -> None:
        """Test retrieval with ACL filtering."""
        # Setup
        query = Query(text="test query", kind="page", top_k=5)

        mock_repository.get_accessible_item_ids = AsyncMock(
            return_value={"item1", "item2"}
        )

        metadata1 = ItemMetadata(
            item_id="item1", path="/test1", kind="page"
        )
        metadata2 = ItemMetadata(
            item_id="item2", path="/test2", kind="page"
        )
        metadata3 = ItemMetadata(
            item_id="item3", path="/test3", kind="page"
        )

        mock_chunks = [
            DocumentChunk(
                item_id="item1",
                chunk_id=0,
                text="chunk1",
                metadata=metadata1,
                score=0.9,
            ),
            DocumentChunk(
                item_id="item3",
                chunk_id=0,
                text="chunk3",
                metadata=metadata3,
                score=0.85,
            ),  # Should be filtered out
            DocumentChunk(
                item_id="item2",
                chunk_id=0,
                text="chunk2",
                metadata=metadata2,
                score=0.8,
            ),
        ]

        mock_vector_store.search = AsyncMock(return_value=mock_chunks)

        # Execute
        results = await service.retrieve(query, use_acl_filter=True)

        # Verify
        assert len(results) == 2
        assert all(chunk.item_id in {"item1", "item2"} for chunk in results)
        mock_embedder.embed_query.assert_called_once_with("test query")
        mock_repository.get_accessible_item_ids.assert_called_once()

    @pytest.mark.asyncio
    async def test_retrieve_without_acl_filter(
        self,
        service: RetrievalService,
        mock_vector_store: Mock,
    ) -> None:
        """Test retrieval without ACL filtering."""
        query = Query(text="test", top_k=3)

        metadata = ItemMetadata(
            item_id="item1", path="/test", kind="page"
        )
        mock_chunks = [
            DocumentChunk(
                item_id="item1",
                chunk_id=i,
                text=f"chunk{i}",
                metadata=metadata,
                score=0.9,
            )
            for i in range(3)
        ]

        mock_vector_store.search = AsyncMock(return_value=mock_chunks)

        results = await service.retrieve(query, use_acl_filter=False)

        assert len(results) == 3


class TestGenerationService:
    """Test GenerationService."""

    @pytest.fixture
    def mock_llm_client(self) -> Mock:
        """Create mock LLM client."""
        return Mock()

    @pytest.fixture
    def service(self, mock_llm_client: Mock) -> GenerationService:
        """Create generation service."""
        return GenerationService(llm_client=mock_llm_client)

    @pytest.mark.asyncio
    async def test_generate_answer(
        self,
        service: GenerationService,
        mock_llm_client: Mock,
    ) -> None:
        """Test answer generation."""
        query = Query(text="What is X?")
        metadata = ItemMetadata(
            item_id="item1",
            path="/test",
            kind="page",
            title="Test Page",
        )
        chunks = [
            DocumentChunk(
                item_id="item1",
                chunk_id=0,
                text="X is a test",
                metadata=metadata,
                score=0.9,
            )
        ]

        mock_llm_client.generate = AsyncMock(
            return_value="X is a test [item1:0]"
        )

        answer = await service.generate(query, chunks)

        assert "X is a test" in answer
        mock_llm_client.generate.assert_called_once()

    def test_compose_prompt(self, service: GenerationService) -> None:
        """Test prompt composition."""
        metadata = ItemMetadata(
            item_id="test",
            path="/test",
            kind="page",
            title="Test",
        )
        chunks = [
            DocumentChunk(
                item_id="test",
                chunk_id=0,
                text="content",
                metadata=metadata,
            )
        ]

        prompt = service._compose_prompt("question?", chunks)

        assert "CONTEXT:" in prompt
        assert "QUESTION:" in prompt
        assert "question?" in prompt
        assert "[test:0]" in prompt
        assert "content" in prompt


class TestRAGOrchestrator:
    """Test RAGOrchestrator."""

    @pytest.fixture
    def mock_retrieval(self) -> Mock:
        """Create mock retrieval service."""
        return Mock()

    @pytest.fixture
    def mock_generation(self) -> Mock:
        """Create mock generation service."""
        return Mock()

    @pytest.fixture
    def orchestrator(
        self, mock_retrieval: Mock, mock_generation: Mock
    ) -> RAGOrchestrator:
        """Create RAG orchestrator."""
        return RAGOrchestrator(
            retrieval_service=mock_retrieval,
            generation_service=mock_generation,
            enable_reranking=True,
        )

    @pytest.mark.asyncio
    async def test_ask_success(
        self,
        orchestrator: RAGOrchestrator,
        mock_retrieval: Mock,
        mock_generation: Mock,
    ) -> None:
        """Test successful RAG query."""
        query = Query(text="test question")

        metadata = ItemMetadata(
            item_id="item1", path="/test", kind="page", title="Test"
        )
        chunks = [
            DocumentChunk(
                item_id="item1",
                chunk_id=0,
                text="answer",
                metadata=metadata,
                score=0.9,
            )
        ]

        mock_retrieval.retrieve = AsyncMock(return_value=chunks)
        mock_generation.generate = AsyncMock(
            return_value="The answer is X [item1:0]"
        )

        response = await orchestrator.ask(query)

        assert "answer" in response.answer
        assert len(response.sources) == 1
        assert response.sources[0].item_id == "item1"

    @pytest.mark.asyncio
    async def test_ask_no_results(
        self,
        orchestrator: RAGOrchestrator,
        mock_retrieval: Mock,
    ) -> None:
        """Test RAG query with no results."""
        query = Query(text="test")
        mock_retrieval.retrieve = AsyncMock(return_value=[])

        response = await orchestrator.ask(query)

        assert "don't have enough information" in response.answer
        assert len(response.sources) == 0

    def test_rerank_chunks(self, orchestrator: RAGOrchestrator) -> None:
        """Test chunk reranking by score."""
        metadata = ItemMetadata(
            item_id="item", path="/test", kind="page"
        )
        chunks = [
            DocumentChunk(
                item_id="item",
                chunk_id=0,
                text="low",
                metadata=metadata,
                score=0.5,
            ),
            DocumentChunk(
                item_id="item",
                chunk_id=1,
                text="high",
                metadata=metadata,
                score=0.9,
            ),
            DocumentChunk(
                item_id="item",
                chunk_id=2,
                text="mid",
                metadata=metadata,
                score=0.7,
            ),
        ]

        reranked = orchestrator._rerank(chunks)

        assert reranked[0].score == 0.9
        assert reranked[1].score == 0.7
        assert reranked[2].score == 0.5
