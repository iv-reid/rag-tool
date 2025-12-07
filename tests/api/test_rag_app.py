import json
from contextlib import asynccontextmanager

from fastapi.testclient import TestClient

import rag.app as rag_app
from rag.domain.models import Query, RAGResponse, Source


class StubOrchestrator:
    async def ask(self, query: Query) -> RAGResponse:
        source = Source(
            id="item1:0",
            item_id="item1",
            chunk_id=0,
            path="/docs/item1",
            title="Item One",
            lang="en",
        )
        return RAGResponse(answer="Stub answer", sources=[source], query=query)

    async def ask_stream(self, query: Query):
        payload = {
            "answer": "Stub streamed answer",
            "sources": [
                {
                    "id": "item1:0",
                    "item_id": "item1",
                    "chunk_id": 0,
                    "path": "/docs/item1",
                    "title": "Item One",
                    "lang": "en",
                }
            ],
        }
        yield json.dumps(payload)

    async def draft_proposal(
        self, opportunity_name: str, client_id: str, similar_count: int = 5
    ) -> dict:
        source = Source(
            id="prop1:0",
            item_id="prop1",
            chunk_id=0,
            path="/proposals/prop1",
            title="Proposal",
            lang="en",
        )
        return {"content": "Proposal draft", "sources": [source]}

    async def draft_status_report(
        self,
        project_name: str,
        project_id: str,
        client_id: str,
        period: str = "week",
    ) -> dict:
        source = Source(
            id="deliv1:0",
            item_id="deliv1",
            chunk_id=0,
            path="/deliverables/deliv1",
            title="Homepage",
            lang="en",
        )
        return {"report": "Status report", "sources": [source]}


@asynccontextmanager
async def stub_lifespan(app):
    original_orchestrator = rag_app.orchestrator
    rag_app.orchestrator = StubOrchestrator()
    try:
        yield
    finally:
        rag_app.orchestrator = original_orchestrator


def make_client() -> TestClient:
    rag_app.app.router.lifespan_context = stub_lifespan
    return TestClient(rag_app.app)


def test_ask_endpoint_returns_answer():
    client = make_client()
    with client:
        response = client.post(
            "/ask",
            json={
                "qtext": "What is status?",
                "client_id": "client-123",
                "k": 3,
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["answer"] == "Stub answer"
        assert payload["sources"]


def test_ask_stream_endpoint_streams_sse():
    client = make_client()
    with client.stream(
        "POST",
        "/ask/stream",
        json={
            "qtext": "Stream question",
            "client_id": "client-123",
        },
    ) as response:
        assert response.status_code == 200
        body = b"".join(response.iter_bytes())
        assert b"data:" in body
        assert b"Stub streamed answer" in body


def test_draft_proposal_endpoint():
    client = make_client()
    with client:
        response = client.post(
            "/rag/draft/proposal",
            json={
                "opportunity_name": "New Website",
                "client_id": "client-123",
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["content"] == "Proposal draft"
        assert payload["sources"][0]["item_id"] == "prop1"


def test_draft_status_endpoint():
    client = make_client()
    with client:
        response = client.post(
            "/rag/draft/status",
            json={
                "project_id": "proj-1",
                "project_name": "Migration",
                "client_id": "client-123",
                "period": "week",
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["report"] == "Status report"
        assert payload["sources"][0]["item_id"] == "deliv1"
