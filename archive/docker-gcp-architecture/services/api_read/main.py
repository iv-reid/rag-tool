"""
Read API FastAPI application.

Query-side API for CQRS pattern, reads from Materialize views.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import structlog

from shared.exceptions import DomainError
from shared.logging_config import setup_logging
from shared.middleware import (
    correlation_id_middleware,
    logging_middleware,
    error_handling_middleware,
)
from shared.openapi import customize_openapi
from shared.version import get_version_info

from .config import settings
from .deps import (
    get_cache_backend,
    get_db_pool,
    close_db_pool,
)
from .routes import pipeline, projects, finance, clients


# Setup structured logging
setup_logging(
    service_name="api-read",
    log_level=settings.log_level,
    json_logs=settings.json_logs,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Application lifespan manager.

    Handles startup and shutdown events.
    """
    # Startup
    logger.info(
        "read_api_starting",
        version=__package__,
        environment=settings.environment,
        database_url=settings.materialize_dsn,
    )

    # Initialize database pool
    try:
        db_pool = await get_db_pool()
        app.state.db_pool = db_pool
        async with db_pool.acquire() as conn:
            await conn.execute("SELECT 1")
    except Exception as exc:
        logger.error("read_api_startup_db_check_failed", error=str(exc))

    # Initialize cache backend (in-memory by default)
    cache_backend = get_cache_backend()
    app.state.cache_backend = cache_backend

    yield

    # Shutdown
    logger.info("read_api_shutting_down")
    try:
        await close_db_pool()
    except Exception as exc:
        logger.warning("read_api_db_close_failed", error=str(exc))

    cache_backend = getattr(app.state, "cache_backend", None)
    close_fn = getattr(cache_backend, "close", None)
    if callable(close_fn):
        try:
            close_fn()
        except Exception as exc:
            logger.warning("read_api_cache_close_failed", error=str(exc))


# Create FastAPI app
app = FastAPI(
    title="Agency OS - Read API",
    description="Query API for materialized views (CQRS read side)",
    version=get_version_info()["version"],
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "OPTIONS"],  # Read-only API
    allow_headers=["*"],
)

# Custom middleware
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(logging_middleware)
app.middleware("http")(error_handling_middleware)


# Exception handlers
@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    """Handle domain errors with 400 Bad Request."""
    logger.warning(
        "domain_error",
        error=str(exc),
        error_type=type(exc).__name__,
        path=request.url.path,
    )
    return JSONResponse(
        status_code=400,
        content={
            "error": "domain_error",
            "message": str(exc),
            "type": type(exc).__name__,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected errors with 500 Internal Server Error."""
    logger.error(
        "unexpected_error",
        error=str(exc),
        error_type=type(exc).__name__,
        path=request.url.path,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "message": "An unexpected error occurred",
        },
    )


# Health check
@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    """
    Health check endpoint.

    Returns service status and dependencies.
    """
    db_status = "healthy"
    view_status = "healthy"
    cache_status = "disabled"

    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            await conn.execute("SELECT 1")
    except Exception as exc:
        db_status = f"error: {exc}"

    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1 FROM mv_project_health LIMIT 1")
    except Exception as exc:
        view_status = f"error: {exc}"

    cache_backend = getattr(app.state, "cache_backend", None)
    if cache_backend is None:
        cache_backend = get_cache_backend()

    from services.api_read.cache import NullCache  # local import to avoid cycles

    if isinstance(cache_backend, NullCache):
        cache_status = "disabled"
    else:
        try:
            test_key = "healthcheck"
            await cache_backend.set(test_key, True, ttl_seconds=1)
            cached = await cache_backend.get(test_key)
            cache_status = "healthy" if cached is not None else "error: miss"
        except Exception as exc:
            cache_status = f"error: {exc}"

    return {
        "status": "healthy" if db_status == "healthy" and view_status == "healthy" else "degraded",
        "service": "api-read",
        "version": get_version_info()["version"],
        "dependencies": {
            "database": db_status,
            "materialize_views": view_status,
            "cache": cache_status,
        },
    }


# Include routers
app.include_router(pipeline.router, prefix="/pipeline", tags=["Pipeline"])
app.include_router(projects.router, prefix="/projects", tags=["Projects"])
app.include_router(finance.router, prefix="/finance", tags=["Finance"])
app.include_router(clients.router, prefix="/clients", tags=["Clients"])


# Customize OpenAPI schema
app.openapi = customize_openapi(app)  # type: ignore


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,  # Different port from command API (8000)
        reload=settings.environment == "development",
        log_config=None,  # Use structlog instead
    )
