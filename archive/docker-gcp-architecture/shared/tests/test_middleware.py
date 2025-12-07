"""
Comprehensive tests for shared/middleware.py

Tests cover:
1. Security headers middleware
2. Correlation ID middleware
3. Request timing middleware
4. Error handling middleware
5. Metrics middleware
6. Request validation middleware
7. Middleware integration
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.testclient import TestClient

from shared.middleware import (
    setup_middleware,
    SecurityHeadersMiddleware,
    CorrelationIDMiddleware,
    RequestTimingMiddleware,
    ErrorHandlingMiddleware,
    MetricsMiddleware,
    RequestValidationMiddleware,
)
from shared.exceptions import APIError, BadRequestError, StreamLakehouseError


@pytest.fixture
def app():
    """Create a test FastAPI application."""
    app = FastAPI()

    @app.get("/test")
    async def test_endpoint():
        return {"message": "test"}

    @app.post("/test")
    async def test_post():
        return {"message": "posted"}

    @app.get("/error")
    async def error_endpoint():
        raise ValueError("Test error")

    @app.get("/api-error")
    async def api_error_endpoint():
        raise BadRequestError("Bad request", details={"field": "test"})

    @app.get("/lakehouse-error")
    async def lakehouse_error_endpoint():
        raise StreamLakehouseError("Lakehouse error", details={"code": "TEST"})

    return app


class TestSecurityHeadersMiddleware:
    """Test security headers middleware."""

    def test_security_headers_are_added(self, app):
        """All security headers should be added to response."""
        app.add_middleware(SecurityHeadersMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        assert response.status_code == 200
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["X-XSS-Protection"] == "1; mode=block"
        assert "Strict-Transport-Security" in response.headers
        assert "Content-Security-Policy" in response.headers
        assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert "Permissions-Policy" in response.headers

    def test_security_headers_on_error_response(self, app):
        """Security headers should be present even on error responses."""
        app.add_middleware(SecurityHeadersMiddleware)
        client = TestClient(app)

        response = client.get("/error")

        # Even on error, security headers should be present
        assert "X-Content-Type-Options" in response.headers
        assert "X-Frame-Options" in response.headers

    def test_hsts_header_includes_subdomains(self, app):
        """HSTS header should include subdomains."""
        app.add_middleware(SecurityHeadersMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        hsts_header = response.headers["Strict-Transport-Security"]
        assert "includeSubDomains" in hsts_header
        assert "max-age" in hsts_header

    def test_csp_header_restricts_sources(self, app):
        """CSP header should restrict sources."""
        app.add_middleware(SecurityHeadersMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        csp_header = response.headers["Content-Security-Policy"]
        assert "default-src 'self'" in csp_header
        assert "script-src 'self'" in csp_header


class TestCorrelationIDMiddleware:
    """Test correlation ID middleware."""

    def test_generates_correlation_id_if_missing(self, app):
        """Middleware should generate correlation ID if not provided."""
        app.add_middleware(CorrelationIDMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        assert "X-Correlation-ID" in response.headers
        assert len(response.headers["X-Correlation-ID"]) > 0

    def test_preserves_existing_correlation_id(self, app):
        """Middleware should preserve correlation ID from request."""
        app.add_middleware(CorrelationIDMiddleware)
        client = TestClient(app)

        correlation_id = "test-correlation-123"
        response = client.get("/test", headers={"X-Correlation-ID": correlation_id})

        assert response.headers["X-Correlation-ID"] == correlation_id

    def test_different_requests_get_different_ids(self, app):
        """Different requests should get different correlation IDs."""
        app.add_middleware(CorrelationIDMiddleware)
        client = TestClient(app)

        response1 = client.get("/test")
        response2 = client.get("/test")

        id1 = response1.headers["X-Correlation-ID"]
        id2 = response2.headers["X-Correlation-ID"]

        assert id1 != id2

    def test_correlation_id_is_uuid_format(self, app):
        """Generated correlation ID should be UUID format."""
        app.add_middleware(CorrelationIDMiddleware)
        client = TestClient(app)

        response = client.get("/test")
        correlation_id = response.headers["X-Correlation-ID"]

        # UUID should have 4 hyphens
        assert correlation_id.count("-") == 4


class TestRequestTimingMiddleware:
    """Test request timing middleware."""

    def test_adds_process_time_header(self, app):
        """Middleware should add X-Process-Time header."""
        app.add_middleware(RequestTimingMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        assert "X-Process-Time" in response.headers
        process_time = float(response.headers["X-Process-Time"])
        assert process_time > 0
        assert process_time < 1  # Should be very fast for test endpoint

    def test_process_time_increases_with_slow_endpoint(self, app):
        """Process time should reflect actual processing time."""
        @app.get("/slow")
        async def slow_endpoint():
            await asyncio.sleep(0.1)
            return {"message": "slow"}

        app.add_middleware(RequestTimingMiddleware)
        client = TestClient(app)

        response = client.get("/slow")

        process_time = float(response.headers["X-Process-Time"])
        assert process_time >= 0.1  # At least 100ms

    @patch("shared.middleware.logger")
    def test_logs_request_start_and_completion(self, mock_logger, app):
        """Middleware should log request start and completion."""
        app.add_middleware(RequestTimingMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        # Should have at least 2 log calls (start and completion)
        assert mock_logger.info.call_count >= 2

        # Check that logged events include expected keys
        calls = mock_logger.info.call_args_list
        assert any("request_started" in str(call) for call in calls)
        assert any("request_completed" in str(call) for call in calls)


class TestErrorHandlingMiddleware:
    """Test error handling middleware."""

    def test_handles_api_error(self, app):
        """APIError should be caught and formatted properly."""
        app.add_middleware(ErrorHandlingMiddleware)
        client = TestClient(app)

        response = client.get("/api-error")

        assert response.status_code == 400
        data = response.json()
        assert "error" in data
        assert data["error"] == "Bad request"
        assert "error_code" in data
        assert "details" in data
        assert data["details"]["field"] == "test"

    def test_handles_stream_lakehouse_error(self, app):
        """StreamLakehouseError should return 500 with error details."""
        app.add_middleware(ErrorHandlingMiddleware)
        client = TestClient(app)

        response = client.get("/lakehouse-error")

        assert response.status_code == 500
        data = response.json()
        assert "error" in data
        assert data["error"] == "Lakehouse error"
        assert data["details"]["code"] == "TEST"

    def test_handles_unexpected_exception(self, app):
        """Unexpected exceptions should return generic error."""
        app.add_middleware(ErrorHandlingMiddleware)
        client = TestClient(app)

        response = client.get("/error")

        assert response.status_code == 500
        data = response.json()
        assert data["error"] == "Internal server error"
        assert data["error_code"] == "INTERNAL_SERVER_ERROR"
        assert data["details"] == {}

    def test_error_response_is_json(self, app):
        """Error responses should be JSON."""
        app.add_middleware(ErrorHandlingMiddleware)
        client = TestClient(app)

        response = client.get("/error")

        assert response.headers["content-type"].startswith("application/json")

    @patch("shared.middleware.logger")
    def test_logs_errors(self, mock_logger, app):
        """Middleware should log errors."""
        app.add_middleware(ErrorHandlingMiddleware)
        client = TestClient(app)

        response = client.get("/error")

        # Should log the error
        assert mock_logger.exception.called or mock_logger.error.called


class TestMetricsMiddleware:
    """Test metrics middleware."""

    def test_tracks_request_count(self, app):
        """Middleware should track request count."""
        metrics_middleware = MetricsMiddleware(app)
        app.add_middleware(BaseHTTPMiddleware, dispatch=metrics_middleware.dispatch)
        client = TestClient(app)

        # Make multiple requests
        client.get("/test")
        client.get("/test")
        client.get("/test")

        metrics = metrics_middleware.get_metrics()
        assert "GET:/test" in metrics
        assert metrics["GET:/test"]["count"] == 3

    def test_tracks_request_duration(self, app):
        """Middleware should track request duration."""
        metrics_middleware = MetricsMiddleware(app)
        app.add_middleware(BaseHTTPMiddleware, dispatch=metrics_middleware.dispatch)
        client = TestClient(app)

        client.get("/test")

        metrics = metrics_middleware.get_metrics()
        assert "GET:/test" in metrics
        assert "avg_duration" in metrics["GET:/test"]
        assert "min_duration" in metrics["GET:/test"]
        assert "max_duration" in metrics["GET:/test"]
        assert metrics["GET:/test"]["avg_duration"] > 0

    def test_separate_metrics_per_endpoint(self, app):
        """Different endpoints should have separate metrics."""
        metrics_middleware = MetricsMiddleware(app)
        app.add_middleware(BaseHTTPMiddleware, dispatch=metrics_middleware.dispatch)
        client = TestClient(app)

        client.get("/test")
        client.post("/test")

        metrics = metrics_middleware.get_metrics()
        assert "GET:/test" in metrics
        assert "POST:/test" in metrics
        assert metrics["GET:/test"]["count"] == 1
        assert metrics["POST:/test"]["count"] == 1

    def test_adds_request_count_header(self, app):
        """Middleware should add X-Request-Count header."""
        metrics_middleware = MetricsMiddleware(app)
        app.add_middleware(BaseHTTPMiddleware, dispatch=metrics_middleware.dispatch)
        client = TestClient(app)

        response1 = client.get("/test")
        response2 = client.get("/test")
        response3 = client.get("/test")

        assert response1.headers["X-Request-Count"] == "1"
        assert response2.headers["X-Request-Count"] == "2"
        assert response3.headers["X-Request-Count"] == "3"


class TestRequestValidationMiddleware:
    """Test request validation middleware."""

    def test_rejects_oversized_payload(self, app):
        """Middleware should reject payloads exceeding max size."""
        app.add_middleware(RequestValidationMiddleware)
        client = TestClient(app)

        # Simulate large payload
        large_payload = "x" * (11 * 1024 * 1024)  # 11 MB
        headers = {"content-length": str(len(large_payload))}

        response = client.post("/test", data=large_payload, headers=headers)

        assert response.status_code == 413
        data = response.json()
        assert "too large" in data["error"].lower()

    def test_allows_normal_sized_payload(self, app):
        """Middleware should allow normal-sized payloads."""
        app.add_middleware(RequestValidationMiddleware)
        client = TestClient(app)

        response = client.post("/test", json={"key": "value"})

        assert response.status_code == 200

    def test_validates_content_type_for_post(self, app):
        """Middleware should validate content-type for POST requests."""
        app.add_middleware(RequestValidationMiddleware)
        client = TestClient(app)

        # POST with invalid content-type
        response = client.post("/test", data="text data", headers={"content-type": "text/plain"})

        assert response.status_code == 415
        data = response.json()
        assert "unsupported media type" in data["error"].lower()

    def test_allows_json_content_type(self, app):
        """Middleware should allow application/json content-type."""
        app.add_middleware(RequestValidationMiddleware)
        client = TestClient(app)

        response = client.post("/test", json={"key": "value"})

        assert response.status_code == 200

    def test_get_requests_not_validated_for_content_type(self, app):
        """GET requests should not be validated for content-type."""
        app.add_middleware(RequestValidationMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        assert response.status_code == 200


class TestMiddlewareIntegration:
    """Test multiple middleware working together."""

    def test_multiple_middleware_chain_correctly(self, app):
        """Multiple middleware should work together."""
        app.add_middleware(SecurityHeadersMiddleware)
        app.add_middleware(CorrelationIDMiddleware)
        app.add_middleware(RequestTimingMiddleware)
        client = TestClient(app)

        response = client.get("/test")

        # All middleware should add their headers
        assert "X-Content-Type-Options" in response.headers  # Security
        assert "X-Correlation-ID" in response.headers  # Correlation
        assert "X-Process-Time" in response.headers  # Timing

    def test_error_handling_works_with_other_middleware(self, app):
        """Error handling should work with other middleware."""
        app.add_middleware(ErrorHandlingMiddleware)
        app.add_middleware(SecurityHeadersMiddleware)
        app.add_middleware(CorrelationIDMiddleware)
        client = TestClient(app)

        response = client.get("/error")

        # Error should be handled
        assert response.status_code == 500
        data = response.json()
        assert "error" in data

        # Other middleware should still work
        assert "X-Content-Type-Options" in response.headers
        assert "X-Correlation-ID" in response.headers

    def test_setup_middleware_configures_all(self):
        """setup_middleware should configure all middleware."""
        app = FastAPI()

        @app.get("/test")
        async def test():
            return {"message": "test"}

        setup_middleware(app, enable_cors=False, enable_gzip=False, enable_rate_limiting=False)
        client = TestClient(app)

        response = client.get("/test")

        # Check that various middleware are active
        assert "X-Content-Type-Options" in response.headers
        assert "X-Correlation-ID" in response.headers
        assert "X-Process-Time" in response.headers


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_middleware_with_streaming_response(self, app):
        """Middleware should work with streaming responses."""
        from starlette.responses import StreamingResponse

        async def generate():
            for i in range(3):
                yield f"data: {i}\n"

        @app.get("/stream")
        async def stream():
            return StreamingResponse(generate(), media_type="text/event-stream")

        app.add_middleware(SecurityHeadersMiddleware)
        app.add_middleware(CorrelationIDMiddleware)
        client = TestClient(app)

        response = client.get("/stream")

        assert response.status_code == 200
        assert "X-Correlation-ID" in response.headers

    def test_middleware_with_empty_response(self, app):
        """Middleware should handle empty responses."""
        @app.get("/empty")
        async def empty():
            return Response(status_code=204)

        app.add_middleware(SecurityHeadersMiddleware)
        client = TestClient(app)

        response = client.get("/empty")

        assert response.status_code == 204
        assert "X-Content-Type-Options" in response.headers

    def test_middleware_with_redirect(self, app):
        """Middleware should handle redirects."""
        from starlette.responses import RedirectResponse

        @app.get("/redirect")
        async def redirect():
            return RedirectResponse(url="/test")

        app.add_middleware(SecurityHeadersMiddleware)
        client = TestClient(app, follow_redirects=False)

        response = client.get("/redirect")

        assert response.status_code == 307
        assert "X-Content-Type-Options" in response.headers


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
