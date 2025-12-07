"""Tests for libs.clients.base.BaseClient."""

from __future__ import annotations

import asyncio
import json

import pytest

from libs.clients.base import BaseClient, ClientConfig
from shared.exceptions import APIError, NotFoundError


class StubResponse:
    """Minimal stub mimicking httpx.Response for unit tests."""

    def __init__(
        self,
        *,
        status_code: int = 200,
        json_data: dict | None = None,
        text_data: str = "",
    ) -> None:
        self.status_code = status_code
        self._json = json_data or {}
        self._text = text_data
        content_str = json.dumps(self._json) if self._json else self._text
        self.content = content_str.encode() if content_str else b""

    def json(self) -> dict:
        return self._json

    @property
    def text(self) -> str:
        return self._text


class StubStreamResponse(StubResponse):
    """Stub response for streaming endpoints."""

    def __init__(
        self,
        *,
        status_code: int = 200,
        lines: list[str] | None = None,
        json_data: dict | None = None,
    ) -> None:
        super().__init__(status_code=status_code, json_data=json_data)
        self._lines = lines or []

    async def aread(self) -> bytes:
        await asyncio.sleep(0)
        return b"\n".join(line.encode() for line in self._lines)

    def aiter_lines(self):  # pragma: no cover - coverage tool struggles with async generators
        async def iterator():
            for line in self._lines:
                await asyncio.sleep(0)
                yield line

        return iterator()


class StubAsyncClient:
    """Stub for httpx.AsyncClient."""

    def __init__(
        self,
        *,
        responses: list[StubResponse] | None = None,
        stream_response: StubStreamResponse | None = None,
    ) -> None:
        self._responses = responses or []
        self._stream_response = stream_response
        self.request_calls: list[dict] = []
        self.stream_calls: list[dict] = []
        self.closed = False

    async def request(self, **kwargs):
        self.request_calls.append(kwargs)
        if not self._responses:
            raise AssertionError("No stub response configured")
        return self._responses.pop(0)

    def stream(self, **kwargs):
        self.stream_calls.append(kwargs)
        if self._stream_response is None:
            raise AssertionError("No stub stream response configured")

        response = self._stream_response

        class _StreamContext:
            async def __aenter__(self_inner):
                return response

            async def __aexit__(self_inner, exc_type, exc, tb):
                return False

        return _StreamContext()

    async def aclose(self) -> None:
        self.closed = True


def make_client(stub: StubAsyncClient) -> BaseClient:
    client = BaseClient(ClientConfig(base_url="https://api.example"))
    client.client = stub
    return client


def test_build_headers_includes_auth_and_correlation():
    config = ClientConfig(base_url="https://api.example", api_key="secret")
    client = BaseClient(config)

    headers = client._build_headers(correlation_id="corr-123")

    assert headers["Content-Type"] == "application/json"
    assert headers["User-Agent"].startswith("AgencyOS-Client")
    assert headers["Authorization"] == "Bearer secret"
    assert headers["X-Correlation-ID"] == "corr-123"


@pytest.mark.asyncio
async def test_request_success_returns_json_payload():
    stub = StubAsyncClient(responses=[StubResponse(json_data={"ok": True})])
    client = make_client(stub)

    payload = await client.post("/accounts", json={"name": "Acme"}, correlation_id="corr")

    assert payload == {"ok": True}
    assert stub.request_calls[0]["method"] == "POST"
    assert stub.request_calls[0]["url"] == "/accounts"
    assert stub.request_calls[0]["headers"]["X-Correlation-ID"] == "corr"


@pytest.mark.asyncio
async def test_request_http_error_raises_specific_exception():
    stub = StubAsyncClient(
        responses=[StubResponse(status_code=404, json_data={"error": "missing"})]
    )
    client = make_client(stub)

    with pytest.raises(NotFoundError):
        await client.get("/missing")


@pytest.mark.asyncio
async def test_stream_returns_sse_chunks_in_order():
    stream_lines = [
        "data: {\"type\":\"token\",\"content\":\"Hello\"}",
        "",
        "data: {\"type\":\"token\",\"content\":\"World\"}",
        "",
        "data: [DONE]",
        "",
    ]
    stub = StubAsyncClient(stream_response=StubStreamResponse(lines=stream_lines))
    client = make_client(stub)

    chunks = []
    async for chunk in client.stream("POST", "/rag/ask/stream", json={"question": "Hi"}):
        chunks.append(chunk)

    assert chunks == [
        '{"type":"token","content":"Hello"}',
        '{"type":"token","content":"World"}',
        "[DONE]",
    ]
    assert stub.stream_calls[0]["method"] == "POST"
    assert stub.stream_calls[0]["url"] == "/rag/ask/stream"


@pytest.mark.asyncio
async def test_stream_http_error_raises_api_error():
    stream_response = StubStreamResponse(
        status_code=500,
        json_data={"error": "boom"},
    )
    stub = StubAsyncClient(stream_response=stream_response)
    client = make_client(stub)

    with pytest.raises(APIError):
        async for _ in client.stream("GET", "/broken"):
            pass
