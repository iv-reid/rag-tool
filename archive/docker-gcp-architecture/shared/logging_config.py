"""
Structured logging configuration for Stream Lakehouse RAG.

This module provides centralized logging setup with:
- Structured logging using structlog
- Correlation IDs for request tracing
- JSON formatting for production
- Human-readable formatting for development
- Integration with OpenTelemetry
"""

import logging
import sys
from contextvars import ContextVar
from typing import Any

import structlog
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

# Context variable for correlation ID
correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def get_correlation_id() -> str | None:
    """Get the current correlation ID from context."""
    return correlation_id_var.get()


def set_correlation_id(correlation_id: str) -> None:
    """Set the correlation ID in context."""
    correlation_id_var.set(correlation_id)


def clear_correlation_id() -> None:
    """Clear the correlation ID from context."""
    correlation_id_var.set(None)


def add_correlation_id(
    logger: logging.Logger,  # noqa: ARG001
    method_name: str,  # noqa: ARG001
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    """Add correlation ID to log record."""
    correlation_id = get_correlation_id()
    if correlation_id:
        event_dict["correlation_id"] = correlation_id
    return event_dict


def add_trace_context(
    logger: logging.Logger,  # noqa: ARG001
    method_name: str,  # noqa: ARG001
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    """Add OpenTelemetry trace context to log record."""
    span = trace.get_current_span()
    if span and span.is_recording():
        ctx = span.get_span_context()
        event_dict["trace_id"] = format(ctx.trace_id, "032x")
        event_dict["span_id"] = format(ctx.span_id, "016x")
        event_dict["trace_flags"] = ctx.trace_flags
    return event_dict


def add_service_context(
    service_name: str,
    service_version: str = "2.0.0",
    environment: str = "production",
) -> structlog.types.Processor:
    """Create processor to add service context to logs."""

    def processor(
        logger: logging.Logger,  # noqa: ARG001
        method_name: str,  # noqa: ARG001
        event_dict: dict[str, Any],
    ) -> dict[str, Any]:
        event_dict["service"] = service_name
        event_dict["version"] = service_version
        event_dict["environment"] = environment
        return event_dict

    return processor


def configure_logging(
    service_name: str,
    *,
    level: str = "INFO",
    json_logs: bool = True,
    service_version: str = "2.0.0",
    environment: str = "production",
) -> None:
    """Configure structured logging for the application.

    Args:
        service_name: Name of the service
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        json_logs: Whether to output logs in JSON format
        service_version: Version of the service
        environment: Environment name (development, staging, production)
    """
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper()),
    )

    # Silence noisy loggers
    logging.getLogger("kafka").setLevel(logging.WARNING)
    logging.getLogger("qdrant_client").setLevel(logging.WARNING)
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
    logging.getLogger("torch").setLevel(logging.WARNING)
    logging.getLogger("transformers").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

    # Common processors for all configurations
    common_processors = [
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        add_correlation_id,
        add_trace_context,
        add_service_context(service_name, service_version, environment),
    ]

    if json_logs:
        # Production configuration with JSON output
        processors = [
            *common_processors,
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ]
    else:
        # Development configuration with colored output
        processors = [
            *common_processors,
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(
                colors=True,
                exception_formatter=structlog.dev.plain_traceback,
            ),
        ]

    # Configure structlog
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    """Get a structured logger instance.

    Args:
        name: Logger name (usually __name__)

    Returns:
        Configured structlog logger
    """
    return structlog.get_logger(name)


class LoggerMixin:
    """Mixin class to add logging capabilities to any class."""

    @property
    def logger(self) -> structlog.BoundLogger:
        """Get logger for this class."""
        return get_logger(self.__class__.__name__)


# Context manager for logging operations
class log_operation:
    """Context manager for logging operations with automatic error handling."""

    def __init__(
        self,
        logger: structlog.BoundLogger,
        operation: str,
        **context: Any,
    ) -> None:
        """Initialize the context manager.

        Args:
            logger: Logger instance
            operation: Name of the operation
            **context: Additional context to log
        """
        self.logger = logger
        self.operation = operation
        self.context = context
        self.span = None

    def __enter__(self) -> "log_operation":
        """Enter the context."""
        self.logger.info(f"{self.operation} started", **self.context)

        # Create OpenTelemetry span if tracing is enabled
        tracer = trace.get_tracer(__name__)
        self.span = tracer.start_span(self.operation)
        if self.span:
            for key, value in self.context.items():
                self.span.set_attribute(key, str(value))

        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> bool:
        """Exit the context."""
        if exc_val:
            self.logger.error(
                f"{self.operation} failed",
                error=str(exc_val),
                error_type=exc_type.__name__ if exc_type else "Unknown",
                **self.context,
            )
            if self.span:
                self.span.set_status(Status(StatusCode.ERROR, str(exc_val)))
                self.span.record_exception(exc_val)
        else:
            self.logger.info(f"{self.operation} completed", **self.context)
            if self.span:
                self.span.set_status(Status(StatusCode.OK))

        if self.span:
            self.span.end()

        return False  # Don't suppress exceptions


# Decorator for automatic operation logging
def log_function(operation: str | None = None) -> Any:
    """Decorator to automatically log function execution.

    Args:
        operation: Custom operation name (defaults to function name)

    Returns:
        Decorated function
    """

    def decorator(func: Any) -> Any:
        import functools

        op_name = operation or func.__name__

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            logger = get_logger(func.__module__)
            with log_operation(logger, op_name, function=func.__name__):
                return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            logger = get_logger(func.__module__)
            with log_operation(logger, op_name, function=func.__name__):
                return func(*args, **kwargs)

        # Return appropriate wrapper based on whether function is async
        import inspect

        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


# FastAPI middleware for request logging
class LoggingMiddleware:
    """Middleware to add correlation IDs and log HTTP requests."""

    def __init__(self, app: Any) -> None:
        """Initialize middleware."""
        self.app = app
        self.logger = get_logger("http")

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        """Handle request."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Generate or extract correlation ID
        import uuid

        headers = dict(scope.get("headers", []))
        correlation_id = headers.get(b"x-correlation-id", str(uuid.uuid4()).encode())
        if isinstance(correlation_id, bytes):
            correlation_id = correlation_id.decode()

        set_correlation_id(correlation_id)

        try:
            await self.app(scope, receive, send)
        finally:
            clear_correlation_id()


__all__ = [
    "configure_logging",
    "get_logger",
    "get_correlation_id",
    "set_correlation_id",
    "clear_correlation_id",
    "LoggerMixin",
    "log_operation",
    "log_function",
    "LoggingMiddleware",
]
