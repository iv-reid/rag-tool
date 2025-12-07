"""
Shared utilities for Stream-Lakehouse-RAG project.

This package provides reusable utilities following functional-first principles:
- Pure functions where possible
- Side effects isolated at module boundaries
- Type-safe configuration
- Comprehensive error handling

Main modules:
- retry: Exponential backoff retry decorators
- circuit_breaker: Circuit breaker pattern for fault tolerance
- observability: OpenTelemetry tracing and correlation IDs
- validation: JSON Schema validation utilities
- config: Type-safe configuration from environment variables
"""

from utils.retry import (
    calculate_backoff_delay,
    should_retry,
    retry_sync,
    retry_async,
    create_retry_callback
)

from utils.circuit_breaker import (
    CircuitState,
    CircuitBreakerConfig,
    CircuitBreakerMetrics,
    CircuitBreaker,
    CircuitBreakerError,
    circuit_breaker
)

from utils.observability import (
    generate_correlation_id,
    extract_trace_context,
    inject_trace_context,
    create_span_attributes,
    initialize_tracer,
    get_tracer,
    trace_function,
    trace_async_function,
    traced_operation,
    set_correlation_id,
    get_correlation_id,
    ensure_correlation_id,
    correlation_context
)

from utils.validation import (
    ValidationResult,
    SchemaValidationError,
    validate_against_schema,
    validate_required_fields,
    validate_field_types,
    load_schema_from_file,
    load_schema_from_string,
    validate_event,
    create_validator,
    get_schema_cache
)

from utils.config import (
    parse_bool,
    parse_int,
    parse_float,
    parse_list,
    parse_dict,
    get_env,
    get_env_typed,
    ConfigurationError,
    RedpandaConfig,
    MaterializeConfig,
    QdrantConfig,
    OllamaConfig,
    ObservabilityConfig,
    EmbedderConfig,
    APIConfig,
    RAGConfig,
    ServiceConfig
)

# Version
__version__ = "1.0.0"

# Public API
__all__ = [
    # Retry utilities
    "calculate_backoff_delay",
    "should_retry",
    "retry_sync",
    "retry_async",
    "create_retry_callback",

    # Circuit breaker
    "CircuitState",
    "CircuitBreakerConfig",
    "CircuitBreakerMetrics",
    "CircuitBreaker",
    "CircuitBreakerError",
    "circuit_breaker",

    # Observability
    "generate_correlation_id",
    "extract_trace_context",
    "inject_trace_context",
    "create_span_attributes",
    "initialize_tracer",
    "get_tracer",
    "trace_function",
    "trace_async_function",
    "traced_operation",
    "set_correlation_id",
    "get_correlation_id",
    "ensure_correlation_id",
    "correlation_context",

    # Validation
    "ValidationResult",
    "SchemaValidationError",
    "validate_against_schema",
    "validate_required_fields",
    "validate_field_types",
    "load_schema_from_file",
    "load_schema_from_string",
    "validate_event",
    "create_validator",
    "get_schema_cache",

    # Configuration
    "parse_bool",
    "parse_int",
    "parse_float",
    "parse_list",
    "parse_dict",
    "get_env",
    "get_env_typed",
    "ConfigurationError",
    "RedpandaConfig",
    "MaterializeConfig",
    "QdrantConfig",
    "OllamaConfig",
    "ObservabilityConfig",
    "EmbedderConfig",
    "APIConfig",
    "RAGConfig",
    "ServiceConfig",
]
