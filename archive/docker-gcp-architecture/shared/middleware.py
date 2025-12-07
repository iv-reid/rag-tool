"""
FastAPI middleware components for Stream Lakehouse RAG.

This module provides reusable middleware for:
- Request validation and sanitization
- Response compression and caching
- Security headers
- Metrics collection
- Error handling
"""

import os
import time
from typing import Any, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from shared.exceptions import APIError, StreamLakehouseError
from shared.logging_config import get_logger, set_correlation_id

logger = get_logger(__name__)


def setup_middleware(
    app: FastAPI,
    *,
    enable_cors: bool = True,
    enable_gzip: bool = True,
    enable_rate_limiting: bool = True,
    rate_limit: str = "100/minute",
) -> None:
    """Configure all middleware for the FastAPI application.

    Args:
        app: FastAPI application instance
        enable_cors: Whether to enable CORS
        enable_gzip: Whether to enable response compression
        enable_rate_limiting: Whether to enable rate limiting
        rate_limit: Rate limit string (e.g., "100/minute")
    """
    # Security headers middleware
    app.add_middleware(SecurityHeadersMiddleware)

    # Request timing and logging middleware
    app.add_middleware(RequestTimingMiddleware)

    # Correlation ID middleware
    app.add_middleware(CorrelationIDMiddleware)

    # Error handling middleware
    app.add_middleware(ErrorHandlingMiddleware)

    # GZIP compression
    if enable_gzip:
        app.add_middleware(GZipMiddleware, minimum_size=1000)

    # CORS - SECURITY: Never use wildcard in production
    if enable_cors:
        # Get allowed origins from environment variable
        # Format: CORS_ALLOWED_ORIGINS="https://example.com,https://app.example.com"
        allowed_origins_str = os.getenv("CORS_ALLOWED_ORIGINS", "")

        if allowed_origins_str:
            allowed_origins = [origin.strip() for origin in allowed_origins_str.split(",")]
        else:
            # Default to localhost for development only
            # PRODUCTION MUST set CORS_ALLOWED_ORIGINS environment variable
            allowed_origins = [
                "http://localhost:3000",
                "http://localhost:8000",
                "http://127.0.0.1:3000",
                "http://127.0.0.1:8000",
            ]
            logger.warning(
                "CORS_ALLOWED_ORIGINS not set - using localhost defaults (DEV ONLY)",
                allowed_origins=allowed_origins
            )

        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
            allow_headers=["Content-Type", "Authorization", "X-Correlation-ID"],
            expose_headers=["X-Correlation-ID", "X-Request-ID"],
        )

    # Rate limiting
    if enable_rate_limiting:
        # Get Redis storage URI from environment
        # Format: RATE_LIMIT_STORAGE_URI="redis://localhost:6379" or "redis://10.0.0.1:6379"
        storage_uri = os.getenv("REDIS_URL", "redis://localhost:6379")

        if "localhost" in storage_uri:
            logger.warning(
                "Rate limiting using local Redis - ensure Redis is available. "
                "Set REDIS_URL for production."
            )

        limiter = Limiter(
            key_func=get_remote_address,
            default_limits=[rate_limit],
            storage_uri=storage_uri,
        )
        app.state.limiter = limiter
        app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware to add security headers to all responses."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Add security headers to response."""
        response = await call_next(request)

        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'"
        )
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=()"
        )

        return response


class CorrelationIDMiddleware(BaseHTTPMiddleware):
    """Middleware to handle correlation IDs for request tracing."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Extract or generate correlation ID and add to context."""
        import uuid

        # Extract correlation ID from header or generate new one
        correlation_id = request.headers.get("X-Correlation-ID")
        if not correlation_id:
            correlation_id = str(uuid.uuid4())

        # Store in context
        set_correlation_id(correlation_id)

        # Process request
        response = await call_next(request)

        # Add correlation ID to response headers
        response.headers["X-Correlation-ID"] = correlation_id

        return response


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """Middleware to track request processing time and log requests."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Time the request and log details."""
        start_time = time.time()

        # Log incoming request
        logger.info(
            "request_started",
            method=request.method,
            path=request.url.path,
            client=request.client.host if request.client else "unknown",
        )

        # Process request
        response = await call_next(request)

        # Calculate processing time
        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = str(process_time)

        # Log completed request
        logger.info(
            "request_completed",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            process_time=f"{process_time:.3f}s",
        )

        return response


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """Middleware to handle exceptions and return consistent error responses."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Handle exceptions and format error responses."""
        try:
            return await call_next(request)
        except APIError as e:
            # Handle known API errors
            logger.warning(
                "api_error",
                error=str(e),
                status_code=e.status_code,
                details=e.details,
            )
            return JSONResponse(
                status_code=e.status_code,
                content={
                    "error": e.message,
                    "error_code": e.__class__.__name__,
                    "details": e.details,
                },
            )
        except StreamLakehouseError as e:
            # Handle known application errors
            logger.error("application_error", error=str(e), details=e.details)
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": e.message,
                    "error_code": e.__class__.__name__,
                    "details": e.details,
                },
            )
        except Exception as e:
            # Handle unexpected errors
            logger.exception("unexpected_error", error=str(e))
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": "Internal server error",
                    "error_code": "INTERNAL_SERVER_ERROR",
                    "details": {},
                },
            )


class MetricsMiddleware(BaseHTTPMiddleware):
    """Middleware to collect request metrics."""

    def __init__(self, app: Any) -> None:
        """Initialize metrics middleware."""
        super().__init__(app)
        self.request_count: dict[str, int] = {}
        self.request_duration: dict[str, list[float]] = {}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Collect metrics for the request."""
        start_time = time.time()

        # Process request
        response = await call_next(request)

        # Record metrics
        duration = time.time() - start_time
        path_key = f"{request.method}:{request.url.path}"

        self.request_count[path_key] = self.request_count.get(path_key, 0) + 1

        if path_key not in self.request_duration:
            self.request_duration[path_key] = []
        self.request_duration[path_key].append(duration)

        # Add metrics headers
        response.headers["X-Request-Count"] = str(self.request_count[path_key])

        return response

    def get_metrics(self) -> dict[str, Any]:
        """Get collected metrics."""
        metrics = {}
        for path, count in self.request_count.items():
            durations = self.request_duration[path]
            metrics[path] = {
                "count": count,
                "avg_duration": sum(durations) / len(durations),
                "min_duration": min(durations),
                "max_duration": max(durations),
            }
        return metrics


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """Middleware to validate and sanitize requests."""

    MAX_BODY_SIZE = 10 * 1024 * 1024  # 10 MB

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Validate request before processing."""
        # Check content length
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.MAX_BODY_SIZE:
            return JSONResponse(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                content={
                    "error": "Request body too large",
                    "error_code": "PAYLOAD_TOO_LARGE",
                    "max_size": self.MAX_BODY_SIZE,
                },
            )

        # Validate content type for POST/PUT/PATCH
        if request.method in ("POST", "PUT", "PATCH"):
            content_type = request.headers.get("content-type", "")
            if not content_type.startswith(("application/json", "multipart/form-data")):
                return JSONResponse(
                    status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                    content={
                        "error": "Unsupported media type",
                        "error_code": "UNSUPPORTED_MEDIA_TYPE",
                        "supported_types": ["application/json", "multipart/form-data"],
                    },
                )

        return await call_next(request)


__all__ = [
    "setup_middleware",
    "SecurityHeadersMiddleware",
    "CorrelationIDMiddleware",
    "RequestTimingMiddleware",
    "ErrorHandlingMiddleware",
    "MetricsMiddleware",
    "RequestValidationMiddleware",
]
