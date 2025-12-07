"""
OpenTelemetry tracing and observability utilities.

This module provides pure functions and helpers for distributed tracing,
correlation IDs, and observability across services.

Key principles:
- Pure functions for creating trace contexts
- Isolated side effects for tracer initialization
- Correlation ID utilities for request tracking
- Decorator pattern for automatic tracing
"""

import functools
import uuid
from contextlib import contextmanager
from typing import Optional, Dict, Any, Callable, TypeVar

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION
from opentelemetry.trace import Status, StatusCode, SpanKind
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

F = TypeVar('F', bound=Callable)


# ============================================================================
# Pure Functions (No Side Effects)
# ============================================================================

def generate_correlation_id() -> str:
    """
    Generate a unique correlation ID for request tracking.

    Pure function (except for UUID generation which uses randomness).

    Returns:
        UUID string in format: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"

    Example:
        >>> correlation_id = generate_correlation_id()
        >>> len(correlation_id)
        36
    """
    return str(uuid.uuid4())


def extract_trace_context(headers: Dict[str, str]) -> Dict[str, str]:
    """
    Extract W3C trace context from HTTP headers.

    Pure function that parses headers without side effects.

    Args:
        headers: HTTP headers dictionary

    Returns:
        Dictionary with traceparent and tracestate if present

    Example:
        >>> headers = {"traceparent": "00-abc123-def456-01"}
        >>> context = extract_trace_context(headers)
        >>> "traceparent" in context
        True
    """
    context = {}

    # W3C Trace Context headers
    if "traceparent" in headers:
        context["traceparent"] = headers["traceparent"]
    if "tracestate" in headers:
        context["tracestate"] = headers["tracestate"]

    return context


def inject_trace_context(carrier: Dict[str, str]) -> Dict[str, str]:
    """
    Inject current trace context into a carrier dictionary.

    This function has side effects (reads current trace context) but
    returns a new dictionary without modifying the input.

    Args:
        carrier: Dictionary to inject context into (not modified)

    Returns:
        New dictionary with trace context injected

    Example:
        >>> headers = {"Content-Type": "application/json"}
        >>> headers_with_trace = inject_trace_context(headers)
        >>> "traceparent" in headers_with_trace
        True
    """
    propagator = TraceContextTextMapPropagator()
    carrier_copy = carrier.copy()
    propagator.inject(carrier_copy)
    return carrier_copy


def create_span_attributes(**kwargs: Any) -> Dict[str, Any]:
    """
    Create a dictionary of span attributes with validation.

    Pure function that creates standardized span attributes.

    Args:
        **kwargs: Key-value pairs for span attributes

    Returns:
        Dictionary of validated span attributes

    Example:
        >>> attrs = create_span_attributes(
        ...     http_method="GET",
        ...     http_url="https://api.example.com",
        ...     http_status_code=200
        ... )
        >>> attrs["http.method"]
        'GET'
    """
    # Map common attributes to OpenTelemetry semantic conventions
    attribute_map = {
        "http_method": "http.method",
        "http_url": "http.url",
        "http_status_code": "http.status_code",
        "db_system": "db.system",
        "db_operation": "db.operation",
        "messaging_system": "messaging.system",
        "messaging_destination": "messaging.destination",
    }

    attributes = {}
    for key, value in kwargs.items():
        # Use semantic convention name if available
        attr_key = attribute_map.get(key, key)
        # Only include non-None values
        if value is not None:
            attributes[attr_key] = value

    return attributes


# ============================================================================
# Tracer Initialization (Side Effects Isolated)
# ============================================================================

def initialize_tracer(
    service_name: str,
    service_version: str = "1.0.0",
    otlp_endpoint: Optional[str] = None,
    console_export: bool = False
) -> trace.Tracer:
    """
    Initialize OpenTelemetry tracer with proper configuration.

    This function has side effects (sets global tracer provider) but
    encapsulates all tracing setup in one place.

    Args:
        service_name: Name of the service for tracing
        service_version: Version of the service
        otlp_endpoint: Optional OTLP endpoint (e.g., "http://jaeger:4317")
        console_export: If True, also export traces to console for debugging

    Returns:
        Configured tracer instance

    Example:
        ```python
        tracer = initialize_tracer(
            service_name="api-service",
            service_version="1.0.0",
            otlp_endpoint="http://jaeger:4317"
        )
        ```
    """
    # Create resource with service information
    resource = Resource.create({
        SERVICE_NAME: service_name,
        SERVICE_VERSION: service_version,
    })

    # Create tracer provider
    provider = TracerProvider(resource=resource)

    # Add OTLP exporter if endpoint provided
    if otlp_endpoint:
        otlp_exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
        provider.add_span_processor(BatchSpanProcessor(otlp_exporter))

    # Add console exporter for debugging
    if console_export:
        console_exporter = ConsoleSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(console_exporter))

    # Set as global tracer provider
    trace.set_tracer_provider(provider)

    # Return tracer for this service
    return trace.get_tracer(service_name, service_version)


def get_tracer(name: str = __name__) -> trace.Tracer:
    """
    Get a tracer instance.

    Args:
        name: Name for the tracer (typically __name__)

    Returns:
        Tracer instance

    Example:
        ```python
        tracer = get_tracer(__name__)
        with tracer.start_as_current_span("operation"):
            # Do work
            pass
        ```
    """
    return trace.get_tracer(name)


# ============================================================================
# Tracing Decorators
# ============================================================================

def trace_function(
    span_name: Optional[str] = None,
    span_kind: SpanKind = SpanKind.INTERNAL,
    attributes: Optional[Dict[str, Any]] = None
) -> Callable[[F], F]:
    """
    Decorator to automatically trace function execution.

    Args:
        span_name: Optional custom span name (defaults to function name)
        span_kind: Type of span (INTERNAL, CLIENT, SERVER, PRODUCER, CONSUMER)
        attributes: Optional dict of span attributes

    Returns:
        Decorated function with automatic tracing

    Example:
        ```python
        @trace_function(
            span_name="fetch_user_data",
            span_kind=SpanKind.CLIENT,
            attributes={"service": "user-api"}
        )
        def get_user(user_id: str) -> dict:
            # Function implementation
            return {"id": user_id, "name": "Alice"}
        ```
    """
    def decorator(func: F) -> F:
        # Get tracer for this module
        tracer = get_tracer(func.__module__)

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Use custom span name or function name
            name = span_name or func.__name__

            # Start span
            with tracer.start_as_current_span(
                name,
                kind=span_kind,
                attributes=attributes or {}
            ) as span:
                try:
                    # Execute function
                    result = func(*args, **kwargs)

                    # Mark span as successful
                    span.set_status(Status(StatusCode.OK))
                    return result

                except Exception as e:
                    # Record exception in span
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise

        return wrapper  # type: ignore

    return decorator


def trace_async_function(
    span_name: Optional[str] = None,
    span_kind: SpanKind = SpanKind.INTERNAL,
    attributes: Optional[Dict[str, Any]] = None
) -> Callable[[F], F]:
    """
    Decorator to automatically trace async function execution.

    Args:
        span_name: Optional custom span name (defaults to function name)
        span_kind: Type of span (INTERNAL, CLIENT, SERVER, PRODUCER, CONSUMER)
        attributes: Optional dict of span attributes

    Returns:
        Decorated async function with automatic tracing

    Example:
        ```python
        @trace_async_function(
            span_name="fetch_user_data_async",
            span_kind=SpanKind.CLIENT
        )
        async def get_user_async(user_id: str) -> dict:
            # Async function implementation
            return {"id": user_id, "name": "Bob"}
        ```
    """
    def decorator(func: F) -> F:
        # Get tracer for this module
        tracer = get_tracer(func.__module__)

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # Use custom span name or function name
            name = span_name or func.__name__

            # Start span
            with tracer.start_as_current_span(
                name,
                kind=span_kind,
                attributes=attributes or {}
            ) as span:
                try:
                    # Execute async function
                    result = await func(*args, **kwargs)

                    # Mark span as successful
                    span.set_status(Status(StatusCode.OK))
                    return result

                except Exception as e:
                    # Record exception in span
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise

        return wrapper  # type: ignore

    return decorator


# ============================================================================
# Context Managers for Manual Tracing
# ============================================================================

@contextmanager
def traced_operation(
    operation_name: str,
    span_kind: SpanKind = SpanKind.INTERNAL,
    attributes: Optional[Dict[str, Any]] = None
):
    """
    Context manager for manual span creation.

    Args:
        operation_name: Name of the operation
        span_kind: Type of span
        attributes: Optional span attributes

    Yields:
        Active span

    Example:
        ```python
        with traced_operation("database_query", attributes={"db": "postgres"}):
            # Execute database query
            result = db.execute(query)
        ```
    """
    tracer = get_tracer()

    with tracer.start_as_current_span(
        operation_name,
        kind=span_kind,
        attributes=attributes or {}
    ) as span:
        try:
            yield span
            span.set_status(Status(StatusCode.OK))
        except Exception as e:
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.record_exception(e)
            raise


# ============================================================================
# Correlation ID Utilities
# ============================================================================

class CorrelationContext:
    """
    Thread-local storage for correlation IDs.

    This provides a way to maintain correlation IDs across function calls
    within the same thread/request.
    """

    def __init__(self):
        import threading
        self._local = threading.local()

    def set_correlation_id(self, correlation_id: str) -> None:
        """Set correlation ID for current context."""
        self._local.correlation_id = correlation_id

    def get_correlation_id(self) -> Optional[str]:
        """Get correlation ID from current context."""
        return getattr(self._local, 'correlation_id', None)

    def clear_correlation_id(self) -> None:
        """Clear correlation ID from current context."""
        if hasattr(self._local, 'correlation_id'):
            delattr(self._local, 'correlation_id')


# Global correlation context instance
_correlation_context = CorrelationContext()


def set_correlation_id(correlation_id: str) -> None:
    """
    Set correlation ID for current context.

    Args:
        correlation_id: Correlation ID to set
    """
    _correlation_context.set_correlation_id(correlation_id)
    # Also set as span attribute if span is active
    span = trace.get_current_span()
    if span.is_recording():
        span.set_attribute("correlation.id", correlation_id)


def get_correlation_id() -> Optional[str]:
    """
    Get correlation ID from current context.

    Returns:
        Correlation ID or None if not set
    """
    return _correlation_context.get_correlation_id()


def ensure_correlation_id() -> str:
    """
    Get or create correlation ID for current context.

    Returns:
        Existing or new correlation ID
    """
    correlation_id = get_correlation_id()
    if correlation_id is None:
        correlation_id = generate_correlation_id()
        set_correlation_id(correlation_id)
    return correlation_id


@contextmanager
def correlation_context(correlation_id: Optional[str] = None):
    """
    Context manager for correlation ID scope.

    Args:
        correlation_id: Optional correlation ID (generated if not provided)

    Yields:
        Correlation ID for this context

    Example:
        ```python
        with correlation_context() as cid:
            logger.info(f"Processing request {cid}")
            # All operations in this context share the correlation ID
        ```
    """
    # Generate or use provided correlation ID
    cid = correlation_id or generate_correlation_id()

    # Store previous correlation ID
    previous_cid = get_correlation_id()

    try:
        # Set new correlation ID
        set_correlation_id(cid)
        yield cid
    finally:
        # Restore previous correlation ID
        if previous_cid:
            set_correlation_id(previous_cid)
        else:
            _correlation_context.clear_correlation_id()
