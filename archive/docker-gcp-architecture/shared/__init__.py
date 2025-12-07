"""
Shared utilities and components for Stream Lakehouse RAG.

This package provides common functionality used across all services:
- Exception hierarchy
- Structured logging
- Middleware components
- OpenAPI documentation helpers
- Retry and circuit breaker utilities
- Distributed tracing
"""

__version__ = "2.0.0"
__author__ = "Stream Lakehouse RAG Team"
__license__ = "MIT"

from shared.exceptions import StreamLakehouseError
from shared.logging_config import configure_logging, get_logger

__all__ = [
    "__version__",
    "StreamLakehouseError",
    "configure_logging",
    "get_logger",
]
