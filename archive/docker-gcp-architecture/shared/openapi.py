"""
OpenAPI documentation enhancements for Stream Lakehouse RAG.

This module provides utilities for rich API documentation with:
- Custom metadata and tags
- Response models
- Example values
- Security schemes
"""

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


def get_api_metadata(
    service_name: str,
    version: str = "2.0.0",
    description: str = "",
) -> dict[str, Any]:
    """Get API metadata for OpenAPI documentation.

    Args:
        service_name: Name of the service
        version: API version
        description: Service description

    Returns:
        Metadata dictionary
    """
    return {
        "title": f"Stream Lakehouse RAG - {service_name}",
        "version": version,
        "description": description,
        "contact": {
            "name": "Stream Lakehouse RAG Team",
            "url": "https://github.com/your-org/stream-lakehouse-rag",
            "email": "support@example.com",
        },
        "license_info": {
            "name": "MIT",
            "url": "https://opensource.org/licenses/MIT",
        },
    }


def get_api_tags() -> list[dict[str, str]]:
    """Get API tags for organizing endpoints.

    Returns:
        List of tag definitions
    """
    return [
        {
            "name": "health",
            "description": "Health check and service status endpoints",
        },
        {
            "name": "items",
            "description": "Item management endpoints for querying materialized views",
        },
        {
            "name": "pages",
            "description": "Page-specific endpoints for content retrieval",
        },
        {
            "name": "rag",
            "description": "Retrieval-Augmented Generation endpoints for Q&A",
        },
        {
            "name": "search",
            "description": "Semantic search endpoints using vector similarity",
        },
        {
            "name": "admin",
            "description": "Administrative endpoints for system management",
        },
        {
            "name": "metrics",
            "description": "Metrics and monitoring endpoints",
        },
    ]


def customize_openapi(app: FastAPI) -> None:
    """Customize OpenAPI schema with additional metadata.

    Args:
        app: FastAPI application instance
    """

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema

        openapi_schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
            tags=app.openapi_tags,
        )

        # Add custom metadata
        openapi_schema["info"]["x-logo"] = {
            "url": "https://example.com/logo.png",
            "altText": "Stream Lakehouse RAG",
        }

        # Add servers
        openapi_schema["servers"] = [
            {
                "url": "http://localhost:8000",
                "description": "Local development",
            },
            {
                "url": "http://localhost:9000",
                "description": "Local RAG service",
            },
            {
                "url": "https://api.example.com",
                "description": "Production API",
            },
        ]

        # Add security schemes
        openapi_schema["components"]["securitySchemes"] = {
            "ApiKeyAuth": {
                "type": "apiKey",
                "in": "header",
                "name": "X-API-Key",
                "description": "API key for authentication",
            },
            "BearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
                "description": "JWT token authentication",
            },
        }

        # Add common response schemas
        openapi_schema["components"]["schemas"]["Error"] = {
            "type": "object",
            "properties": {
                "error": {
                    "type": "string",
                    "description": "Human-readable error message",
                },
                "error_code": {
                    "type": "string",
                    "description": "Machine-readable error code",
                },
                "details": {
                    "type": "object",
                    "description": "Additional error details",
                },
            },
            "required": ["error", "error_code"],
        }

        openapi_schema["components"]["schemas"]["HealthResponse"] = {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["healthy", "degraded", "unhealthy"],
                    "description": "Overall service health status",
                },
                "version": {
                    "type": "string",
                    "description": "Service version",
                },
                "checks": {
                    "type": "object",
                    "description": "Individual health check results",
                    "additionalProperties": {
                        "type": "object",
                        "properties": {
                            "status": {"type": "string"},
                            "message": {"type": "string"},
                        },
                    },
                },
            },
        }

        # Add common headers
        openapi_schema["components"]["headers"] = {
            "X-Correlation-ID": {
                "description": "Correlation ID for request tracing",
                "schema": {"type": "string", "format": "uuid"},
            },
            "X-Process-Time": {
                "description": "Request processing time in seconds",
                "schema": {"type": "number"},
            },
            "X-Request-Count": {
                "description": "Total request count for this endpoint",
                "schema": {"type": "integer"},
            },
        }

        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi


# Common response examples
HEALTH_RESPONSE_EXAMPLE = {
    "status": "healthy",
    "version": "2.0.0",
    "checks": {
        "database": {
            "status": "healthy",
            "message": "Connected to Materialize",
        },
        "vector_store": {
            "status": "healthy",
            "message": "Qdrant collection available",
        },
    },
}

ERROR_RESPONSE_EXAMPLE = {
    "error": "Resource not found",
    "error_code": "NOT_FOUND",
    "details": {
        "resource_type": "item",
        "resource_id": "unknown-id",
    },
}

ITEM_EXAMPLE = {
    "id": "home",
    "parent_id": "root",
    "path": "/content/home",
    "kind": "page",
    "metadata": {
        "title": "Welcome Home",
        "lang": "en",
    },
    "data": {
        "body": "<h1>Welcome to Stream Lakehouse RAG</h1>",
    },
    "version": 1,
    "ts": "2025-10-20T12:00:00Z",
}

PAGE_EXAMPLE = {
    "id": "home",
    "path": "/content/home",
    "title": "Welcome Home",
    "lang": "en",
    "body": "Welcome to Stream Lakehouse RAG. This system combines event streaming...",
}

RAG_REQUEST_EXAMPLE = {
    "qtext": "What is this system about?",
    "kind": "page",
    "lang": "en",
    "topk": 5,
    "use_rerank": True,
}

RAG_RESPONSE_EXAMPLE = {
    "answer": (
        "This is a stream-lakehouse system combining event streaming with "
        "Retrieval-Augmented Generation capabilities. It uses Redpanda for "
        "event streaming, Materialize for SQL views, Qdrant for vector search, "
        "and Ollama for local LLM inference."
    ),
    "sources": [
        {
            "id": "home:0",
            "item_id": "home",
            "chunk_id": 0,
            "path": "/content/home",
            "title": "Welcome Home",
            "lang": "en",
            "score": 0.89,
        },
        {
            "id": "about:0",
            "item_id": "about",
            "chunk_id": 0,
            "path": "/content/about",
            "title": "About Us",
            "lang": "en",
            "score": 0.82,
        },
    ],
    "metadata": {
        "retrieval_time": 0.123,
        "generation_time": 2.456,
        "total_time": 2.579,
        "model": "llama3.1",
    },
}

SEARCH_RESPONSE_EXAMPLE = {
    "results": [
        {
            "id": "home:0",
            "item_id": "home",
            "path": "/content/home",
            "title": "Welcome Home",
            "score": 0.89,
            "text": "Welcome to Stream Lakehouse RAG...",
        }
    ],
    "total": 1,
    "query": "stream lakehouse",
}


__all__ = [
    "get_api_metadata",
    "get_api_tags",
    "customize_openapi",
    "HEALTH_RESPONSE_EXAMPLE",
    "ERROR_RESPONSE_EXAMPLE",
    "ITEM_EXAMPLE",
    "PAGE_EXAMPLE",
    "RAG_REQUEST_EXAMPLE",
    "RAG_RESPONSE_EXAMPLE",
    "SEARCH_RESPONSE_EXAMPLE",
]
