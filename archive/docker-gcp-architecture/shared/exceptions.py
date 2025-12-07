"""
Shared exception classes for Stream Lakehouse RAG.

This module provides a comprehensive exception hierarchy for the entire system,
enabling consistent error handling across all services.
"""

from typing import Any


class StreamLakehouseError(Exception):
    """Base exception for all Stream Lakehouse RAG errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        """Initialize the exception.

        Args:
            message: Human-readable error message
            details: Additional context about the error
        """
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def __str__(self) -> str:
        """Return string representation of the error."""
        if self.details:
            return f"{self.message} | Details: {self.details}"
        return self.message


# Configuration Errors
class ConfigurationError(StreamLakehouseError):
    """Raised when there's a configuration problem."""


class MissingConfigError(ConfigurationError):
    """Raised when a required configuration value is missing."""


class InvalidConfigError(ConfigurationError):
    """Raised when a configuration value is invalid."""


# Database Errors
class DatabaseError(StreamLakehouseError):
    """Base class for database-related errors."""


class ConnectionError(DatabaseError):
    """Raised when database connection fails."""


class QueryError(DatabaseError):
    """Raised when a database query fails."""


class TransactionError(DatabaseError):
    """Raised when a database transaction fails."""


class PoolExhaustedError(DatabaseError):
    """Raised when connection pool is exhausted."""


# Event Streaming Errors
class EventStreamError(StreamLakehouseError):
    """Base class for event streaming errors."""


class KafkaConnectionError(EventStreamError):
    """Raised when Kafka connection fails."""


class TopicNotFoundError(EventStreamError):
    """Raised when Kafka topic doesn't exist."""


class MessageSerializationError(EventStreamError):
    """Raised when message serialization/deserialization fails."""


class ConsumerError(EventStreamError):
    """Raised when Kafka consumer encounters an error."""


class ProducerError(EventStreamError):
    """Raised when Kafka producer encounters an error."""


class EventPublishError(EventStreamError):
    """Raised when event publishing fails."""


class OffsetCommitError(EventStreamError):
    """Raised when offset commit fails."""


# Vector Store Errors
class VectorStoreError(StreamLakehouseError):
    """Base class for vector store errors."""


class CollectionNotFoundError(VectorStoreError):
    """Raised when Qdrant collection doesn't exist."""


class VectorInsertError(VectorStoreError):
    """Raised when vector insertion fails."""


class VectorSearchError(VectorStoreError):
    """Raised when vector search fails."""


class EmbeddingDimensionError(VectorStoreError):
    """Raised when embedding dimensions don't match."""


# Embedding Errors
class EmbeddingError(StreamLakehouseError):
    """Base class for embedding-related errors."""


class ModelLoadError(EmbeddingError):
    """Raised when embedding model fails to load."""


class EmbeddingGenerationError(EmbeddingError):
    """Raised when embedding generation fails."""


class TokenLimitExceededError(EmbeddingError):
    """Raised when input exceeds model's token limit."""


# LLM Errors
class LLMError(StreamLakehouseError):
    """Base class for LLM-related errors."""


class LLMConnectionError(LLMError):
    """Raised when LLM service connection fails."""


class LLMTimeoutError(LLMError):
    """Raised when LLM request times out."""


class LLMRateLimitError(LLMError):
    """Raised when LLM rate limit is exceeded."""


class LLMGenerationError(LLMError):
    """Raised when LLM generation fails."""


class ContextLengthError(LLMError):
    """Raised when context exceeds LLM's maximum length."""


class ModelNotFoundError(LLMError):
    """Raised when specified LLM model doesn't exist."""


# RAG Errors
class RAGError(StreamLakehouseError):
    """Base class for RAG pipeline errors."""


class RetrievalError(RAGError):
    """Raised when document retrieval fails."""


class RerankingError(RAGError):
    """Raised when reranking fails."""


class GenerationError(RAGError):
    """Raised when answer generation fails."""


class NoResultsError(RAGError):
    """Raised when no relevant documents are found."""


# Validation Errors
class ValidationError(StreamLakehouseError):
    """Base class for validation errors."""


class SchemaValidationError(ValidationError):
    """Raised when data doesn't match expected schema."""


class InputValidationError(ValidationError):
    """Raised when user input is invalid."""


class EventValidationError(ValidationError):
    """Raised when event data is invalid."""


# Business Logic Errors
class BusinessLogicError(StreamLakehouseError):
    """Base class for business logic errors."""


class ItemNotFoundError(BusinessLogicError):
    """Raised when requested item doesn't exist."""


class ItemAlreadyExistsError(BusinessLogicError):
    """Raised when attempting to create duplicate item."""


class InvalidItemTypeError(BusinessLogicError):
    """Raised when item type is invalid."""


class InvalidOperationError(BusinessLogicError):
    """Raised when operation is not allowed."""


# Retry & Resilience Errors
class RetryError(StreamLakehouseError):
    """Base class for retry-related errors."""


class MaxRetriesExceededError(RetryError):
    """Raised when maximum retry attempts are exceeded."""


class RetryableError(RetryError):
    """Base class for errors that should trigger a retry."""


class NonRetryableError(StreamLakehouseError):
    """Base class for errors that should not trigger a retry."""


class CircuitBreakerError(StreamLakehouseError):
    """Raised when circuit breaker is open."""


class CircuitBreakerOpenError(CircuitBreakerError):
    """Raised when attempting operation with open circuit breaker."""


# API Errors
class APIError(StreamLakehouseError):
    """Base class for API-related errors."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Initialize API error.

        Args:
            message: Human-readable error message
            status_code: HTTP status code
            details: Additional context about the error
        """
        super().__init__(message, details=details)
        self.status_code = status_code


class BadRequestError(APIError):
    """Raised for HTTP 400 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=400, details=details)


class UnauthorizedError(APIError):
    """Raised for HTTP 401 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=401, details=details)


class ForbiddenError(APIError):
    """Raised for HTTP 403 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=403, details=details)


class NotFoundError(APIError):
    """Raised for HTTP 404 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=404, details=details)


class MethodNotAllowedError(APIError):
    """Raised for HTTP 405 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=405, details=details)


class ConflictError(APIError):
    """Raised for HTTP 409 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=409, details=details)


class TooManyRequestsError(APIError):
    """Raised for HTTP 429 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=429, details=details)


class InternalServerError(APIError):
    """Raised for HTTP 500 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=500, details=details)


class ServiceUnavailableError(APIError):
    """Raised for HTTP 503 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=503, details=details)


class GatewayTimeoutError(APIError):
    """Raised for HTTP 504 errors."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=504, details=details)


# Health Check Errors
class HealthCheckError(StreamLakehouseError):
    """Raised when health check fails."""


class DependencyUnhealthyError(HealthCheckError):
    """Raised when a dependency is unhealthy."""


# Observability Errors
class ObservabilityError(StreamLakehouseError):
    """Base class for observability errors."""


class TracingError(ObservabilityError):
    """Raised when tracing fails."""


class MetricsError(ObservabilityError):
    """Raised when metrics collection fails."""


# Resource Errors
class ResourceError(StreamLakehouseError):
    """Base class for resource-related errors."""


class ResourceExhaustedError(ResourceError):
    """Raised when a resource is exhausted."""


class MemoryError(ResourceError):
    """Raised when out of memory."""


class DiskSpaceError(ResourceError):
    """Raised when out of disk space."""


# Timeout Errors
class TimeoutError(StreamLakehouseError):
    """Raised when an operation times out."""


# Helper Functions
def is_retryable(error: Exception) -> bool:
    """Check if an error should trigger a retry.

    Args:
        error: The exception to check

    Returns:
        True if the error is retryable, False otherwise
    """
    retryable_types = (
        ConnectionError,
        DatabaseError,
        KafkaConnectionError,
        VectorStoreError,
        LLMConnectionError,
        LLMTimeoutError,
        TimeoutError,
        ResourceExhaustedError,
        RetryableError,
    )
    non_retryable_types = (
        ValidationError,
        NonRetryableError,
        CircuitBreakerOpenError,
        MaxRetriesExceededError,
    )

    if isinstance(error, non_retryable_types):
        return False
    return isinstance(error, retryable_types)


def get_error_code(error: Exception) -> str:
    """Get a unique error code for the exception.

    Args:
        error: The exception

    Returns:
        Error code string
    """
    return error.__class__.__name__.upper().replace("ERROR", "_ERR")
