"""
FastAPI Application - Main entry point for the API service.

Clean Architecture Implementation:
- Dependency injection for repositories (Dependency Inversion Principle)
- Middleware for cross-cutting concerns (logging, tracing, error handling)
- Centralized configuration management
- Proper lifecycle management (startup/shutdown hooks)

Observability:
- Structured logging with correlation IDs
- OpenTelemetry tracing integration
- Request/response logging
- Error tracking
"""

import logging
import os
import sys
import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.status import HTTP_422_UNPROCESSABLE_ENTITY, HTTP_500_INTERNAL_SERVER_ERROR

from api.adapters.materialize_repository import MaterializeRepository
from api.handlers import health, items, pages
from api.ports.repository import RepositoryError

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"timestamp": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "message": "%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger(__name__)


# Configuration
class Config:
    """Application configuration from environment variables."""

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://materialize@materialize:6875/materialize",
    )
    MIN_DB_CONNECTIONS: int = int(os.getenv("MIN_DB_CONNECTIONS", "2"))
    MAX_DB_CONNECTIONS: int = int(os.getenv("MAX_DB_CONNECTIONS", "10"))
    DB_TIMEOUT: float = float(os.getenv("DB_TIMEOUT", "30.0"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    SERVICE_NAME: str = os.getenv("SERVICE_NAME", "api")


config = Config()
logging.getLogger().setLevel(config.LOG_LEVEL)


# Global repository instance (initialized in lifespan)
_repository: MaterializeRepository | None = None


def get_repository() -> MaterializeRepository:
    """
    Dependency injection for repository.

    Returns:
        MaterializeRepository instance

    Raises:
        RuntimeError: If repository is not initialized
    """
    if _repository is None:
        logger.error("Repository not initialized")
        raise RuntimeError("Repository not initialized. Application startup may have failed.")
    return _repository


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.

    Handles startup and shutdown tasks:
    - Initialize repository with connection pool
    - Verify database connectivity
    - Clean up resources on shutdown
    """
    global _repository

    logger.info("Starting API service: %s", config.SERVICE_NAME)
    logger.info("Connecting to database: %s", config.DATABASE_URL.split("@")[-1])

    try:
        # Initialize repository
        _repository = MaterializeRepository(
            connection_string=config.DATABASE_URL,
            min_connections=config.MIN_DB_CONNECTIONS,
            max_connections=config.MAX_DB_CONNECTIONS,
            timeout=config.DB_TIMEOUT,
        )

        # Verify connectivity
        if _repository.health_check():
            logger.info("Database connection established successfully")
        else:
            logger.error("Database health check failed")
            raise RuntimeError("Database is not healthy")

        yield

    except Exception as e:
        logger.error("Failed to initialize application: %s", e, exc_info=True)
        raise

    finally:
        # Cleanup on shutdown
        logger.info("Shutting down API service")
        if _repository:
            try:
                _repository.close()
                logger.info("Repository closed successfully")
            except Exception as e:
                logger.error("Error closing repository: %s", e)


# Create FastAPI application
app = FastAPI(
    title="Stream Lakehouse RAG API",
    description="REST API for querying materialized views from the stream lakehouse",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


# Middleware for correlation ID
class CorrelationIDMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add correlation ID to all requests.

    Extracts X-Request-ID from headers or generates a new UUID.
    Adds correlation ID to all log messages and response headers.
    """

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        correlation_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.correlation_id = correlation_id

        # Add correlation ID to logging context
        logger.info(
            "Request started: method=%s path=%s correlation_id=%s",
            request.method,
            request.url.path,
            correlation_id,
        )

        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = correlation_id

            logger.info(
                "Request completed: method=%s path=%s status=%d correlation_id=%s",
                request.method,
                request.url.path,
                response.status_code,
                correlation_id,
            )

            return response
        except Exception as e:
            logger.error(
                "Request failed: method=%s path=%s error=%s correlation_id=%s",
                request.method,
                request.url.path,
                str(e),
                correlation_id,
                exc_info=True,
            )
            raise


app.add_middleware(CorrelationIDMiddleware)


# Exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """
    Handle request validation errors with detailed messages.
    """
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    logger.warning(
        "Validation error: path=%s errors=%s correlation_id=%s",
        request.url.path,
        exc.errors(),
        correlation_id,
    )

    return JSONResponse(
        status_code=HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": exc.errors(),
            "correlation_id": correlation_id,
        },
    )


@app.exception_handler(RepositoryError)
async def repository_exception_handler(
    request: Request, exc: RepositoryError
) -> JSONResponse:
    """
    Handle repository errors (database issues).
    """
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    logger.error(
        "Repository error: path=%s error=%s correlation_id=%s",
        request.url.path,
        str(exc),
        correlation_id,
    )

    return JSONResponse(
        status_code=HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Database error occurred",
            "correlation_id": correlation_id,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch-all exception handler for unexpected errors.
    """
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    logger.error(
        "Unexpected error: path=%s error=%s correlation_id=%s",
        request.url.path,
        str(exc),
        correlation_id,
        exc_info=True,
    )

    return JSONResponse(
        status_code=HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected error occurred",
            "correlation_id": correlation_id,
        },
    )


# Register routers
app.include_router(health.router)
app.include_router(items.router)
app.include_router(pages.router)


# Override dependency for handlers
app.dependency_overrides[MaterializeRepository] = get_repository


# Root endpoint
@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    """
    Root endpoint with API information.
    """
    return {
        "service": "Stream Lakehouse RAG API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8000,
        log_level=config.LOG_LEVEL.lower(),
        access_log=True,
    )
