"""Tests for libs.clients.rag_api.RAGAPIClient."""

import pytest

from libs.clients.base import ClientConfig
from libs.clients.rag_api import RAGAPIClient


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method_name,kwargs,expected_path,expected_payload,expected_response,expected_result",
    [
        (
            "ask",
            {
                "question": "Status?",
                "project_id": "proj-1",
                "client_id": "client-1",
                "correlation_id": "corr",
            },
            "/rag/ask",
            {
                "question": "Status?",
                "project_id": "proj-1",
                "client_id": "client-1",
            },
            {"answer": "All good"},
            {"answer": "All good"},
        ),
        (
            "draft_proposal",
            {
                "opportunity_id": "opp-1",
                "similar_count": 3,
            },
            "/rag/draft/proposal",
            {
                "opportunity_id": "opp-1",
                "similar_count": 3,
            },
            {"content": "Draft"},
            {"content": "Draft"},
        ),
        (
            "draft_status_report",
            {
                "project_id": "proj-1",
                "period": "week",
            },
            "/rag/draft/status",
            {
                "project_id": "proj-1",
                "period": "week",
            },
            {"summary": "Done"},
            {"summary": "Done"},
        ),
        (
            "search_documents",
            {
                "query": "contract",
                "project_id": "proj-1",
                "client_id": "client-2",
                "doc_types": ["contract"],
                "limit": 5,
            },
            "/rag/search",
            {
                "query": "contract",
                "project_id": "proj-1",
                "client_id": "client-2",
                "doc_types": ["contract"],
                "limit": 5,
            },
            {"results": [{"id": "doc-1"}]},
            [{"id": "doc-1"}],
        ),
    ],
)
async def test_rag_api_post_methods_delegate_correctly(
    method_name,
    kwargs,
    expected_path,
    expected_payload,
    expected_response,
    expected_result,
):
    client = RAGAPIClient(ClientConfig(base_url="https://api.example"))
    calls = {}

    async def fake_post(path, json=None, correlation_id=None):
        calls["path"] = path
        calls["json"] = json
        calls["correlation_id"] = correlation_id
        return expected_response

    client.post = fake_post

    result = await getattr(client, method_name)(**kwargs)

    assert result == expected_result
    assert calls["path"] == expected_path
    assert calls["json"] == expected_payload


@pytest.mark.asyncio
async def test_ask_streaming_parses_stream_and_returns_dicts():
    client = RAGAPIClient(ClientConfig(base_url="https://api.example"))
    calls = {}

    async def stream_stub(method, path, json=None, correlation_id=None):
        calls["method"] = method
        calls["path"] = path
        calls["json"] = json
        calls["correlation_id"] = correlation_id

        async def iterator():
            yield '{"type": "token", "content": "Hello"}'
            yield "[DONE]"

        return iterator()

    client.stream = stream_stub

    results = []
    async for item in client.ask_streaming(question="Hi there", correlation_id="corr-1"):
        results.append(item)

    assert results == [
        {"type": "token", "content": "Hello"},
        {"type": "done"},
    ]
    assert calls["method"] == "POST"
    assert calls["path"] == "/rag/ask/stream"
    assert calls["json"] == {
        "question": "Hi there",
        "project_id": None,
        "client_id": None,
    }
