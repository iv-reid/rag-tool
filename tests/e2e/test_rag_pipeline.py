from collections import defaultdict
from typing import Any, Dict, List

import pytest

from services.embedder_enhanced.chunker import ChunkingConfig, DocumentChunker
from services.embedder_enhanced.main import EnhancedEmbedderWorker
from services.rag_enhanced.config import Config
from services.rag_enhanced.rag_service import RAGService


class StubEmbedder:
    def __init__(self, dimension: int = 3) -> None:
        self.dimension = dimension

    def get_dimension(self) -> int:
        return self.dimension

    async def embed(self, text: str) -> List[float]:
        value = float(len(text)) or 1.0
        return [value for _ in range(self.dimension)]


class StubTransformer:
    def __init__(self, model_name: str) -> None:
        self.dimension = 3

    def get_sentence_embedding_dimension(self) -> int:
        return self.dimension

    def encode(self, text: str, convert_to_tensor: bool = False, show_progress_bar: bool = False) -> List[float]:
        value = float(len(text)) or 1.0
        return [value for _ in range(self.dimension)]


class StubLLM:
    def __init__(self, base_url: str, model: str, temperature: float = 0.7) -> None:
        self.last_prompt = ""

    async def generate(self, prompt: str, system: str | None = None, max_tokens: int | None = None) -> str:
        self.last_prompt = prompt
        return "Stub answer generated from context"

    async def close(self) -> None:
        return None


class StubQdrant:
    def __init__(self) -> None:
        self.storage: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    def create_collection(self, collection_name: str, vector_size: int) -> None:
        self.storage.setdefault(collection_name, [])

    async def upsert_point(self, collection_name: str, point_id: str, vector: List[float], payload: Dict[str, Any]) -> None:
        self.storage.setdefault(collection_name, [])
        self.storage[collection_name].append({"id": point_id, "vector": vector, "payload": payload})

    async def search(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 5,
        kind_filter: str | None = None,
        lang_filter: str | None = None,
        client_filter: str | None = None,
        project_filter: str | None = None,
        filters: Dict[str, Any] | None = None,
    ) -> List[Dict[str, Any]]:
        items = self.storage.get(collection_name, [])
        results: List[Dict[str, Any]] = []

        for item in items:
            payload = item["payload"]
            merged_filters: Dict[str, Any] = dict(filters or {})
            if client_filter:
                merged_filters["client_id"] = client_filter
            if project_filter:
                merged_filters["project_id"] = project_filter
            if kind_filter:
                merged_filters["kind"] = kind_filter
            if lang_filter:
                merged_filters["lang"] = lang_filter

            if merged_filters and any(
                str(payload.get(key)) != str(value) for key, value in merged_filters.items()
            ):
                continue
            results.append({"id": item["id"], "score": 0.95, **payload})

        return results[:limit]

    async def delete_points(self, collection_name: str, point_ids: List[str]) -> None:
        if collection_name in self.storage:
            self.storage[collection_name] = [item for item in self.storage[collection_name] if item["id"] not in point_ids]


class StubDLQ:
    def send_to_dlq(self, *args: Any, **kwargs: Any) -> None:
        return None


@pytest.fixture()
def stub_qdrant() -> StubQdrant:
    return StubQdrant()


@pytest.fixture()
def stub_embedder() -> StubEmbedder:
    return StubEmbedder()


@pytest.mark.asyncio
async def test_embedder_processes_all_configured_event_types(stub_qdrant: StubQdrant, stub_embedder: StubEmbedder) -> None:
    worker = EnhancedEmbedderWorker.__new__(EnhancedEmbedderWorker)
    worker.chunker = DocumentChunker(ChunkingConfig(chunk_size=50, chunk_overlap=10))
    worker.embedder = stub_embedder
    worker.qdrant = stub_qdrant
    worker.dlq = StubDLQ()

    proposal_event = {
        "type": "ProposalDrafted",
        "occurred_at": "2025-10-20T12:00:00Z",
        "aggregate": {"id": "prop-123"},
        "data": {"title": "Acme RFP", "content": "Detailed proposal contents."},
        "meta": {"account_id": "acct-1", "client_id": "client-1"},
    }

    deliverable_event = {
        "type": "DeliverableSubmitted",
        "occurred_at": "2025-10-21T12:00:00Z",
        "aggregate": {"id": "deliv-123"},
        "data": {"project_id": "proj-9", "milestone_id": "mile-1", "title": "Homepage", "artifact_uri": "s3://example"},
        "meta": {"account_id": "acct-1", "client_id": "client-1"},
    }

    contract_event = {
        "type": "ContractIssued",
        "occurred_at": "2025-10-22T12:00:00Z",
        "aggregate": {"id": "contract-1"},
        "data": {"title": "Master Services", "terms": "Delivery in 6 weeks."},
        "meta": {"account_id": "acct-1", "client_id": "client-1"},
    }

    case_study_event = {
        "type": "CaseStudyPublished",
        "occurred_at": "2025-10-23T12:00:00Z",
        "aggregate": {"id": "case-1"},
        "data": {"title": "Retail Success", "summary": "Improved checkout", "highlights": ["+25% conversion"]},
        "meta": {},
    }

    await worker.process_proposal_event(proposal_event)
    await worker.process_deliverable_event(deliverable_event)
    await worker.process_contract_event(contract_event)
    await worker.process_case_study_event(case_study_event)

    assert "proposals" in stub_qdrant.storage
    assert stub_qdrant.storage["proposals"][0]["payload"]["client_id"] == "client-1"
    assert "deliverables" in stub_qdrant.storage
    assert stub_qdrant.storage["deliverables"][0]["payload"]["project_id"] == "proj-9"
    assert "contracts" in stub_qdrant.storage
    assert "case_studies" in stub_qdrant.storage


@pytest.mark.asyncio
async def test_rag_ask_returns_grounded_answer(monkeypatch: pytest.MonkeyPatch, stub_qdrant: StubQdrant, stub_embedder: StubEmbedder) -> None:
    await stub_qdrant.upsert_point(
        collection_name="proposals",
        point_id="prop-123#chunk_0",
        vector=[1.0, 1.0, 1.0],
        payload={
            "proposal_id": "prop-123",
            "account_id": "acct-1",
            "client_id": "client-1",
            "chunk_text": "Proposal for modern commerce platform.",
            "doc_type": "proposal",
        },
    )

    monkeypatch.setattr("services.rag_enhanced.rag_service.SentenceTransformer", lambda model: StubTransformer(model))
    monkeypatch.setattr("services.rag_enhanced.rag_service.LLMClient", StubLLM)
    monkeypatch.setattr("services.rag_enhanced.rag_service.QdrantService", lambda url: stub_qdrant)

    config = Config(
        qdrant_url="http://qdrant",
        llm_base_url="http://ollama",
        llm_model="stub-llm",
        embedding_model="stub-embedder",
        max_context_tokens=2048,
        temperature=0.1,
        top_k=5,
    )

    rag_service = RAGService(config)
    rag_service.qdrant = stub_qdrant

    result = await rag_service.ask(
        question="What was delivered for the client?",
        client_id="client-1",
        project_id=None,
        limit=3,
    )

    assert result["sources"]
    assert all(source["doc_type"] == "proposal" for source in result["sources"])
    assert result["answer"]


@pytest.mark.asyncio
async def test_rag_draft_proposal_scopes_to_client(monkeypatch: pytest.MonkeyPatch, stub_qdrant: StubQdrant, stub_embedder: StubEmbedder) -> None:
    await stub_qdrant.upsert_point(
        collection_name="proposals",
        point_id="prop-a#chunk_0",
        vector=[1.0],
        payload={
            "proposal_id": "prop-a",
            "client_id": "client-123",
            "chunk_text": "Successful proposal for analytics project.",
            "doc_type": "proposal",
        },
    )
    await stub_qdrant.upsert_point(
        collection_name="proposals",
        point_id="prop-b#chunk_0",
        vector=[1.0],
        payload={
            "proposal_id": "prop-b",
            "client_id": "other-client",
            "chunk_text": "Unrelated proposal",
            "doc_type": "proposal",
        },
    )

    monkeypatch.setattr("services.rag_enhanced.rag_service.SentenceTransformer", lambda model: StubTransformer(model))
    monkeypatch.setattr("services.rag_enhanced.rag_service.LLMClient", StubLLM)
    monkeypatch.setattr("services.rag_enhanced.rag_service.QdrantService", lambda url: stub_qdrant)

    config = Config(
        qdrant_url="http://qdrant",
        llm_base_url="http://ollama",
        llm_model="stub-llm",
        embedding_model="stub-embedder",
        max_context_tokens=2048,
        temperature=0.1,
        top_k=5,
    )

    rag_service = RAGService(config)
    rag_service.qdrant = stub_qdrant

    result = await rag_service.draft_proposal(
        opportunity_id="opp-1",
        client_id="client-123",
        similar_count=5,
    )

    assert result["sources"]
    assert all(src["client_id"] == "client-123" for src in result["sources"])


@pytest.mark.asyncio
async def test_rag_draft_status_filters_by_project(monkeypatch: pytest.MonkeyPatch, stub_qdrant: StubQdrant, stub_embedder: StubEmbedder) -> None:
    await stub_qdrant.upsert_point(
        collection_name="deliverables",
        point_id="deliv-1",
        vector=[1.0],
        payload={
            "deliverable_id": "deliv-1",
            "project_id": "proj-42",
            "client_id": "client-7",
            "chunk_text": "Delivered homepage redesign.",
            "title": "Homepage",
            "doc_type": "deliverable",
        },
    )
    await stub_qdrant.upsert_point(
        collection_name="deliverables",
        point_id="deliv-2",
        vector=[1.0],
        payload={
            "deliverable_id": "deliv-2",
            "project_id": "other-proj",
            "client_id": "client-7",
            "chunk_text": "Unrelated deliverable",
            "title": "Legacy",
            "doc_type": "deliverable",
        },
    )

    monkeypatch.setattr("services.rag_enhanced.rag_service.SentenceTransformer", lambda model: StubTransformer(model))
    monkeypatch.setattr("services.rag_enhanced.rag_service.LLMClient", StubLLM)
    monkeypatch.setattr("services.rag_enhanced.rag_service.QdrantService", lambda url: stub_qdrant)

    config = Config(
        qdrant_url="http://qdrant",
        llm_base_url="http://ollama",
        llm_model="stub-llm",
        embedding_model="stub-embedder",
        max_context_tokens=2048,
        temperature=0.1,
        top_k=5,
    )

    rag_service = RAGService(config)
    rag_service.qdrant = stub_qdrant

    result = await rag_service.draft_status_report(project_id="proj-42", period="week")

    assert result["sources"]
    assert all(src["project_id"] == "proj-42" for src in result["sources"])
