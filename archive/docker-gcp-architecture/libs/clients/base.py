"""
Base HTTP Client

Provides common HTTP client functionality with retry logic, timeout handling,
correlation ID propagation, and OpenTelemetry tracing.
"""

from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx
from opentelemetry import trace
from tenacity import retry, stop_after_attempt, wait_exponential

from shared.exceptions import APIError, BadRequestError, NotFoundError, TooManyRequestsError
from shared.logging_config import get_logger

logger = get_logger(__name__)
tracer = trace.get_tracer(__name__)


@dataclass
class ClientConfig:
    """HTTP client configuration"""

    base_url: str
    timeout: float = 30.0
    max_retries: int = 3
    api_key: Optional[str] = None
    verify_ssl: bool = True


class BaseClient:
    """
    Base HTTP client with Agency OS conventions.

    Features:
    - Automatic retry with exponential backoff
    - Correlation ID propagation
    - OpenTelemetry tracing
    - Structured error handling
    - Request/response logging
    """

    def __init__(self, config: ClientConfig) -> None:
        self.config = config
        self.client = httpx.AsyncClient(
            base_url=config.base_url,
            timeout=config.timeout,
            verify=config.verify_ssl,
        )

    def _build_headers(self, correlation_id: Optional[str] = None) -> Dict[str, str]:
        """Build request headers with auth and correlation ID"""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "AgencyOS-Client/2.0.0",
        }

        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        if correlation_id:
            headers["X-Correlation-ID"] = correlation_id

        return headers

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def _request(
        self,
        method: str,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Make HTTP request with retry logic.

        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            path: API path (e.g., "/accounts")
            json: Request body (for POST/PUT)
            params: Query parameters
            correlation_id: Request correlation ID

        Returns:
            Response JSON

        Raises:
            APIError: On HTTP error
        """
        headers = self._build_headers(correlation_id)

        with tracer.start_as_current_span("http_request") as span:
            span.set_attribute("http.method", method)
            span.set_attribute("http.url", f"{self.config.base_url}{path}")
            span.set_attribute("http.target", path)

            if correlation_id:
                span.set_attribute("correlation.id", correlation_id)

            try:
                response = await self.client.request(
                    method=method,
                    url=path,
                    json=json,
                    params=params,
                    headers=headers,
                )

                span.set_attribute("http.status_code", response.status_code)

                # Handle errors
                if response.status_code >= 400:
                    self._handle_error(response)

                # Success
                logger.info(
                    "http_request_success",
                    method=method,
                    path=path,
                    status_code=response.status_code,
                    correlation_id=correlation_id,
                )

                return response.json() if response.content else {}

            except httpx.TimeoutException as e:
                logger.error("http_request_timeout", method=method, path=path, error=str(e))
                span.set_attribute("error", True)
                raise APIError("Request timeout", details={"path": path, "timeout": self.config.timeout})

            except httpx.RequestError as e:
                logger.error("http_request_error", method=method, path=path, error=str(e))
                span.set_attribute("error", True)
                raise APIError("Request failed", details={"path": path, "error": str(e)})

    def _handle_error(self, response: httpx.Response) -> None:
        """Handle HTTP error responses"""
        try:
            error_data = response.json()
            error_message = error_data.get("error", "Request failed")
            error_details = error_data.get("details", {})
        except Exception:
            error_message = response.text or "Request failed"
            error_details = {}

        if response.status_code == 400:
            raise BadRequestError(error_message, details=error_details)
        elif response.status_code == 404:
            raise NotFoundError(error_message, details=error_details)
        elif response.status_code == 429:
            raise TooManyRequestsError(error_message, details=error_details)
        else:
            raise APIError(
                error_message,
                details={"status_code": response.status_code, **error_details},
            )

    async def get(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Make GET request"""
        return await self._request("GET", path, params=params, correlation_id=correlation_id)

    async def post(
        self,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Make POST request"""
        return await self._request("POST", path, json=json, correlation_id=correlation_id)

    async def put(
        self,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Make PUT request"""
        return await self._request("PUT", path, json=json, correlation_id=correlation_id)

    async def delete(
        self,
        path: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Make DELETE request"""
        return await self._request("DELETE", path, correlation_id=correlation_id)

    async def close(self) -> None:
        """Close HTTP client"""
        await self.client.aclose()

    async def stream(
        self,
        method: str,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Stream response from endpoint (supports SSE and plain text streams)."""
        headers = self._build_headers(correlation_id)
        headers.setdefault("Accept", "text/event-stream")

        with tracer.start_as_current_span("http_stream") as span:
            span.set_attribute("http.method", method)
            span.set_attribute("http.url", f"{self.config.base_url}{path}")
            span.set_attribute("http.target", path)
            span.set_attribute("streaming", True)

            if correlation_id:
                span.set_attribute("correlation.id", correlation_id)

            try:
                async with self.client.stream(
                    method=method,
                    url=path,
                    json=json,
                    params=params,
                    headers=headers,
                ) as response:
                    span.set_attribute("http.status_code", response.status_code)

                    if response.status_code >= 400:
                        # Ensure response body is loaded for error handling
                        await response.aread()
                        self._handle_error(response)

                    logger.info(
                        "http_stream_started",
                        method=method,
                        path=path,
                        correlation_id=correlation_id,
                    )

                    sse_mode = False
                    data_buffer: List[str] = []

                    async for raw_line in response.aiter_lines():
                        line = raw_line.rstrip("\r")

                        if not line:
                            if sse_mode and data_buffer:
                                yield "".join(data_buffer)
                                data_buffer.clear()
                            continue

                        if line.startswith(":"):
                            # Comment line in SSE - ignore
                            continue

                        if line.startswith("data:"):
                            sse_mode = True
                            data_buffer.append(line[5:].lstrip())
                            continue

                        if sse_mode:
                            data_buffer.append(line)
                            continue

                        # Non-SSE fallback: yield raw line
                        yield line

                    if data_buffer:
                        yield "".join(data_buffer)

                    logger.info(
                        "http_stream_completed",
                        method=method,
                        path=path,
                        correlation_id=correlation_id,
                    )

            except httpx.TimeoutException as e:
                logger.error("http_stream_timeout", method=method, path=path, error=str(e))
                span.set_attribute("error", True)
                raise APIError("Stream timeout", details={"path": path, "timeout": self.config.timeout})

            except httpx.RequestError as e:
                logger.error("http_stream_error", method=method, path=path, error=str(e))
                span.set_attribute("error", True)
                raise APIError("Stream failed", details={"path": path, "error": str(e)})
