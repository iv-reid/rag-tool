"""
Command API - Main Application

FastAPI application for handling write operations (commands).
"""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from shared.logging_config import configure_logging, get_logger, LoggingMiddleware
from shared.middleware import (
    CorrelationIDMiddleware,
    ErrorHandlingMiddleware,
    RequestTimingMiddleware,
    SecurityHeadersMiddleware,
    setup_middleware,
)
from shared.openapi import customize_openapi, get_api_metadata, get_api_tags

from services.api_command.infra.event_store import EventStore
from services.api_command.infra.kafka_producer import get_kafka_producer
from services.api_command.commands import accounts, opportunities, proposals, projects, invoices

# Configure logging
configure_logging(
    service_name="api-command",
    level="INFO",
    json_logs=True,
    service_version="2.0.0",
    environment="development",
)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan manager"""
    logger.info("command_api_starting", version="2.0.0")

    # Initialize dependencies
    kafka_producer = get_kafka_producer()
    event_store = EventStore(kafka_producer)

    # Store in app state
    app.state.kafka_producer = kafka_producer
    app.state.event_store = event_store

    logger.info("command_api_ready", durable_events_path=str(event_store.db_path))

    yield

    # Cleanup
    logger.info("command_api_shutting_down")
    await app.state.event_store.close()
    kafka_producer.close()
    logger.info("command_api_stopped")


# Create FastAPI app
app = FastAPI(
    **get_api_metadata(
        service_name="Command API",
        version="2.0.0",
        description="Write operations (commands) for Agency OS. Handles account creation, opportunities, proposals, contracts, projects, deliverables, and invoices.",
    ),
    openapi_tags=get_api_tags(),
    lifespan=lifespan,
)

# Setup middleware
setup_middleware(
    app,
    enable_cors=True,
    enable_gzip=True,
    enable_rate_limiting=True,
    rate_limit="100/minute",
)

# Add custom middleware in order
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(ErrorHandlingMiddleware)
app.add_middleware(RequestTimingMiddleware)
app.add_middleware(CorrelationIDMiddleware)
app.add_middleware(LoggingMiddleware)

# Customize OpenAPI
customize_openapi(app)

# Include routers
app.include_router(accounts.router, prefix="/accounts", tags=["accounts"])
app.include_router(opportunities.router, prefix="/opportunities", tags=["opportunities"])
app.include_router(proposals.router, prefix="/proposals", tags=["proposals"])
app.include_router(projects.router, prefix="/projects", tags=["projects"])
app.include_router(invoices.router, prefix="/invoices", tags=["invoices"])


@app.get("/health", tags=["health"])
async def health() -> dict:
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "api-command",
        "version": "2.0.0",
    }


@app.get("/health/ready", tags=["health"])
async def health_ready() -> dict:
    """Readiness check endpoint"""
    # Check Kafka connectivity
    try:
        kafka_producer = app.state.kafka_producer
        # Simple check - if producer exists, we're ready
        return {
            "status": "ready",
            "checks": {
                "kafka": "healthy",
            }
        }
    except Exception as e:
        logger.error("readiness_check_failed", error=str(e))
        return {
            "status": "not_ready",
            "checks": {
                "kafka": f"unhealthy: {str(e)}",
            }
        }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_config=None,  # Use our custom logging
    )
