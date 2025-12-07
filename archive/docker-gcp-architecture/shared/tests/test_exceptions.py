"""
Comprehensive tests for shared/exceptions.py

Tests cover:
1. Exception hierarchy and inheritance
2. Error context preservation
3. Retry logic helpers
4. API error status codes
5. Error code generation
"""

import pytest
from shared.exceptions import (
    # Base exception
    StreamLakehouseError,
    # Configuration errors
    ConfigurationError,
    MissingConfigError,
    InvalidConfigError,
    # Database errors
    DatabaseError,
    ConnectionError,
    QueryError,
    TransactionError,
    PoolExhaustedError,
    # Event streaming errors
    EventStreamError,
    KafkaConnectionError,
    TopicNotFoundError,
    MessageSerializationError,
    ConsumerError,
    ProducerError,
    EventPublishError,
    OffsetCommitError,
    # Vector store errors
    VectorStoreError,
    CollectionNotFoundError,
    VectorInsertError,
    VectorSearchError,
    EmbeddingDimensionError,
    # Embedding errors
    EmbeddingError,
    ModelLoadError,
    EmbeddingGenerationError,
    TokenLimitExceededError,
    # LLM errors
    LLMError,
    LLMConnectionError,
    LLMTimeoutError,
    LLMRateLimitError,
    LLMGenerationError,
    ContextLengthError,
    ModelNotFoundError,
    # RAG errors
    RAGError,
    RetrievalError,
    RerankingError,
    GenerationError,
    NoResultsError,
    # Validation errors
    ValidationError,
    SchemaValidationError,
    InputValidationError,
    EventValidationError,
    # Business logic errors
    BusinessLogicError,
    ItemNotFoundError,
    ItemAlreadyExistsError,
    InvalidItemTypeError,
    InvalidOperationError,
    # Retry & resilience errors
    RetryError,
    MaxRetriesExceededError,
    RetryableError,
    NonRetryableError,
    CircuitBreakerError,
    CircuitBreakerOpenError,
    # API errors
    APIError,
    BadRequestError,
    UnauthorizedError,
    ForbiddenError,
    NotFoundError,
    MethodNotAllowedError,
    ConflictError,
    TooManyRequestsError,
    InternalServerError,
    ServiceUnavailableError,
    GatewayTimeoutError,
    # Health check errors
    HealthCheckError,
    DependencyUnhealthyError,
    # Observability errors
    ObservabilityError,
    TracingError,
    MetricsError,
    # Resource errors
    ResourceError,
    ResourceExhaustedError,
    MemoryError,
    DiskSpaceError,
    # Timeout errors
    TimeoutError,
    # Helper functions
    is_retryable,
    get_error_code,
)


class TestBaseException:
    """Test base StreamLakehouseError functionality."""

    def test_exception_with_message_only(self):
        """Exception with only message should work."""
        error = StreamLakehouseError("Test error")
        assert error.message == "Test error"
        assert error.details == {}
        assert str(error) == "Test error"

    def test_exception_with_message_and_details(self):
        """Exception with message and details should store both."""
        details = {"key": "value", "count": 42}
        error = StreamLakehouseError("Test error", details=details)
        assert error.message == "Test error"
        assert error.details == details

    def test_exception_string_representation_includes_details(self):
        """String representation should include details when present."""
        details = {"key": "value", "count": 42}
        error = StreamLakehouseError("Test error", details=details)
        error_str = str(error)
        assert "Test error" in error_str
        assert "Details:" in error_str
        assert "key" in error_str
        assert "value" in error_str

    def test_exception_without_details_has_no_details_suffix(self):
        """String representation without details should be clean."""
        error = StreamLakehouseError("Test error")
        assert str(error) == "Test error"
        assert "Details:" not in str(error)

    def test_exception_details_default_to_empty_dict(self):
        """Details should default to empty dict, not None."""
        error = StreamLakehouseError("Test error")
        assert error.details == {}
        assert isinstance(error.details, dict)


class TestExceptionHierarchy:
    """Test exception inheritance hierarchy."""

    def test_configuration_errors_inherit_from_base(self):
        """Configuration errors should inherit from StreamLakehouseError."""
        assert issubclass(ConfigurationError, StreamLakehouseError)
        assert issubclass(MissingConfigError, ConfigurationError)
        assert issubclass(InvalidConfigError, ConfigurationError)

    def test_database_errors_inherit_from_base(self):
        """Database errors should inherit from StreamLakehouseError."""
        assert issubclass(DatabaseError, StreamLakehouseError)
        assert issubclass(ConnectionError, DatabaseError)
        assert issubclass(QueryError, DatabaseError)
        assert issubclass(TransactionError, DatabaseError)
        assert issubclass(PoolExhaustedError, DatabaseError)

    def test_event_streaming_errors_inherit_from_base(self):
        """Event streaming errors should inherit from StreamLakehouseError."""
        assert issubclass(EventStreamError, StreamLakehouseError)
        assert issubclass(KafkaConnectionError, EventStreamError)
        assert issubclass(TopicNotFoundError, EventStreamError)
        assert issubclass(MessageSerializationError, EventStreamError)
        assert issubclass(ConsumerError, EventStreamError)
        assert issubclass(ProducerError, EventStreamError)
        assert issubclass(EventPublishError, EventStreamError)
        assert issubclass(OffsetCommitError, EventStreamError)

    def test_vector_store_errors_inherit_from_base(self):
        """Vector store errors should inherit from StreamLakehouseError."""
        assert issubclass(VectorStoreError, StreamLakehouseError)
        assert issubclass(CollectionNotFoundError, VectorStoreError)
        assert issubclass(VectorInsertError, VectorStoreError)
        assert issubclass(VectorSearchError, VectorStoreError)
        assert issubclass(EmbeddingDimensionError, VectorStoreError)

    def test_llm_errors_inherit_from_base(self):
        """LLM errors should inherit from StreamLakehouseError."""
        assert issubclass(LLMError, StreamLakehouseError)
        assert issubclass(LLMConnectionError, LLMError)
        assert issubclass(LLMTimeoutError, LLMError)
        assert issubclass(LLMRateLimitError, LLMError)

    def test_validation_errors_inherit_from_base(self):
        """Validation errors should inherit from StreamLakehouseError."""
        assert issubclass(ValidationError, StreamLakehouseError)
        assert issubclass(SchemaValidationError, ValidationError)
        assert issubclass(InputValidationError, ValidationError)
        assert issubclass(EventValidationError, ValidationError)

    def test_api_errors_inherit_from_base(self):
        """API errors should inherit from StreamLakehouseError."""
        assert issubclass(APIError, StreamLakehouseError)
        assert issubclass(BadRequestError, APIError)
        assert issubclass(UnauthorizedError, APIError)
        assert issubclass(ForbiddenError, APIError)
        assert issubclass(NotFoundError, APIError)


class TestAPIErrors:
    """Test API error status codes and functionality."""

    def test_api_error_has_status_code(self):
        """APIError should have status_code attribute."""
        error = APIError("Test error", status_code=500)
        assert error.status_code == 500

    def test_api_error_default_status_code_is_500(self):
        """APIError without explicit status code should default to 500."""
        error = APIError("Test error")
        assert error.status_code == 500

    def test_bad_request_error_has_400_status(self):
        """BadRequestError should have status code 400."""
        error = BadRequestError("Bad request")
        assert error.status_code == 400
        assert error.message == "Bad request"

    def test_unauthorized_error_has_401_status(self):
        """UnauthorizedError should have status code 401."""
        error = UnauthorizedError("Unauthorized")
        assert error.status_code == 401

    def test_forbidden_error_has_403_status(self):
        """ForbiddenError should have status code 403."""
        error = ForbiddenError("Forbidden")
        assert error.status_code == 403

    def test_not_found_error_has_404_status(self):
        """NotFoundError should have status code 404."""
        error = NotFoundError("Not found")
        assert error.status_code == 404

    def test_method_not_allowed_error_has_405_status(self):
        """MethodNotAllowedError should have status code 405."""
        error = MethodNotAllowedError("Method not allowed")
        assert error.status_code == 405

    def test_conflict_error_has_409_status(self):
        """ConflictError should have status code 409."""
        error = ConflictError("Conflict")
        assert error.status_code == 409

    def test_too_many_requests_error_has_429_status(self):
        """TooManyRequestsError should have status code 429."""
        error = TooManyRequestsError("Rate limited")
        assert error.status_code == 429

    def test_internal_server_error_has_500_status(self):
        """InternalServerError should have status code 500."""
        error = InternalServerError("Internal error")
        assert error.status_code == 500

    def test_service_unavailable_error_has_503_status(self):
        """ServiceUnavailableError should have status code 503."""
        error = ServiceUnavailableError("Service unavailable")
        assert error.status_code == 503

    def test_gateway_timeout_error_has_504_status(self):
        """GatewayTimeoutError should have status code 504."""
        error = GatewayTimeoutError("Gateway timeout")
        assert error.status_code == 504

    def test_api_errors_preserve_details(self):
        """API errors should preserve details dict."""
        details = {"field": "email", "reason": "invalid format"}
        error = BadRequestError("Invalid input", details=details)
        assert error.details == details
        assert error.status_code == 400


class TestRetryLogic:
    """Test is_retryable helper function."""

    def test_connection_error_is_retryable(self):
        """ConnectionError should be retryable."""
        error = ConnectionError("Connection failed")
        assert is_retryable(error) is True

    def test_database_error_is_retryable(self):
        """DatabaseError should be retryable."""
        error = DatabaseError("Database error")
        assert is_retryable(error) is True

    def test_kafka_connection_error_is_retryable(self):
        """KafkaConnectionError should be retryable."""
        error = KafkaConnectionError("Kafka connection failed")
        assert is_retryable(error) is True

    def test_vector_store_error_is_retryable(self):
        """VectorStoreError should be retryable."""
        error = VectorStoreError("Vector store error")
        assert is_retryable(error) is True

    def test_llm_connection_error_is_retryable(self):
        """LLMConnectionError should be retryable."""
        error = LLMConnectionError("LLM connection failed")
        assert is_retryable(error) is True

    def test_llm_timeout_error_is_retryable(self):
        """LLMTimeoutError should be retryable."""
        error = LLMTimeoutError("LLM timeout")
        assert is_retryable(error) is True

    def test_timeout_error_is_retryable(self):
        """TimeoutError should be retryable."""
        error = TimeoutError("Timeout")
        assert is_retryable(error) is True

    def test_resource_exhausted_error_is_retryable(self):
        """ResourceExhaustedError should be retryable."""
        error = ResourceExhaustedError("Resource exhausted")
        assert is_retryable(error) is True

    def test_retryable_error_is_retryable(self):
        """RetryableError should be retryable."""
        error = RetryableError("Retryable error")
        assert is_retryable(error) is True

    def test_validation_error_is_not_retryable(self):
        """ValidationError should not be retryable."""
        error = ValidationError("Validation failed")
        assert is_retryable(error) is False

    def test_non_retryable_error_is_not_retryable(self):
        """NonRetryableError should not be retryable."""
        error = NonRetryableError("Non-retryable error")
        assert is_retryable(error) is False

    def test_circuit_breaker_open_error_is_not_retryable(self):
        """CircuitBreakerOpenError should not be retryable."""
        error = CircuitBreakerOpenError("Circuit breaker open")
        assert is_retryable(error) is False

    def test_max_retries_exceeded_error_is_not_retryable(self):
        """MaxRetriesExceededError should not be retryable."""
        error = MaxRetriesExceededError("Max retries exceeded")
        assert is_retryable(error) is False

    def test_generic_exception_is_not_retryable(self):
        """Generic Exception should not be retryable."""
        error = Exception("Generic error")
        assert is_retryable(error) is False

    def test_value_error_is_not_retryable(self):
        """ValueError should not be retryable."""
        error = ValueError("Invalid value")
        assert is_retryable(error) is False


class TestErrorCodeGeneration:
    """Test get_error_code helper function."""

    def test_error_code_removes_error_suffix(self):
        """get_error_code should remove 'Error' suffix and uppercase."""
        error = DatabaseError("Database error")
        code = get_error_code(error)
        assert code == "DATABASE_ERR"

    def test_error_code_for_various_exceptions(self):
        """Test error code generation for various exception types."""
        test_cases = [
            (ConnectionError("test"), "CONNECTION_ERR"),
            (ValidationError("test"), "VALIDATION_ERR"),
            (NotFoundError("test"), "NOTFOUND_ERR"),
            (BadRequestError("test"), "BADREQUEST_ERR"),
            (KafkaConnectionError("test"), "KAFKACONNECTION_ERR"),
            (LLMTimeoutError("test"), "LLMTIMEOUT_ERR"),
        ]

        for error, expected_code in test_cases:
            code = get_error_code(error)
            assert code == expected_code

    def test_error_code_handles_non_error_suffix(self):
        """get_error_code should handle classes without 'Error' suffix."""
        # Manually create an exception class without 'Error' suffix
        class CustomException(Exception):
            pass

        error = CustomException("test")
        code = get_error_code(error)
        assert code == "CUSTOMEXCEPTION_ERR"


class TestErrorContextPreservation:
    """Test that error context is preserved through exception chain."""

    def test_details_preserved_in_nested_exceptions(self):
        """Details should be preserved when raising exceptions."""
        original_details = {"service": "database", "query": "SELECT *"}
        error = DatabaseError("Query failed", details=original_details)

        # Simulate catching and re-raising
        try:
            raise error
        except DatabaseError as e:
            assert e.details == original_details

    def test_multiple_levels_of_exceptions(self):
        """Test exception details through multiple levels."""
        # Level 1: Database error
        db_error = QueryError("Query failed", details={"table": "users"})

        # Level 2: Wrap in transaction error
        try:
            raise db_error
        except QueryError as e:
            tx_error = TransactionError("Transaction failed", details={"original_error": str(e)})
            assert "original_error" in tx_error.details

    def test_error_details_can_be_complex_objects(self):
        """Error details should support complex nested objects."""
        details = {
            "request": {
                "method": "POST",
                "path": "/api/users",
                "body": {"name": "test"}
            },
            "response": {
                "status": 400,
                "errors": ["field1", "field2"]
            },
            "metadata": {
                "correlation_id": "123-456",
                "timestamp": "2025-01-01T00:00:00Z"
            }
        }
        error = BadRequestError("Invalid request", details=details)
        assert error.details == details
        assert error.details["request"]["method"] == "POST"
        assert len(error.details["response"]["errors"]) == 2


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_exception_with_none_details(self):
        """Exception with None details should use empty dict."""
        error = StreamLakehouseError("Test error", details=None)
        assert error.details == {}

    def test_exception_with_empty_message(self):
        """Exception with empty message should work."""
        error = StreamLakehouseError("")
        assert error.message == ""
        assert str(error) == ""

    def test_exception_with_very_long_message(self):
        """Exception with very long message should work."""
        long_message = "x" * 10000
        error = StreamLakehouseError(long_message)
        assert error.message == long_message
        assert len(str(error)) == 10000

    def test_exception_with_special_characters_in_message(self):
        """Exception message with special characters should work."""
        special_message = "Error: \n\t\r\x00 <script>alert('xss')</script>"
        error = StreamLakehouseError(special_message)
        assert error.message == special_message

    def test_exception_details_with_none_values(self):
        """Exception details can contain None values."""
        details = {"key1": None, "key2": "value"}
        error = StreamLakehouseError("Test", details=details)
        assert error.details["key1"] is None
        assert error.details["key2"] == "value"

    def test_error_code_with_lowercase_error(self):
        """get_error_code should handle 'error' in lowercase."""
        class CustomError(Exception):
            pass

        error = CustomError("test")
        code = get_error_code(error)
        assert "ERR" in code.upper()


class TestSpecificErrorTypes:
    """Test specific error type behaviors."""

    def test_missing_config_error(self):
        """MissingConfigError should work with config name."""
        error = MissingConfigError("DATABASE_URL is required", details={"config": "DATABASE_URL"})
        assert "DATABASE_URL" in error.message
        assert error.details["config"] == "DATABASE_URL"

    def test_invalid_config_error(self):
        """InvalidConfigError should work with validation details."""
        error = InvalidConfigError(
            "Invalid port number",
            details={"config": "PORT", "value": "not-a-number", "expected": "integer"}
        )
        assert error.details["config"] == "PORT"
        assert error.details["expected"] == "integer"

    def test_pool_exhausted_error(self):
        """PoolExhaustedError should include pool details."""
        error = PoolExhaustedError(
            "Connection pool exhausted",
            details={"pool_size": 10, "active": 10, "waiting": 5}
        )
        assert error.details["pool_size"] == 10
        assert error.details["active"] == 10

    def test_embedding_dimension_error(self):
        """EmbeddingDimensionError should include dimension details."""
        error = EmbeddingDimensionError(
            "Dimension mismatch",
            details={"expected": 768, "got": 512}
        )
        assert error.details["expected"] == 768
        assert error.details["got"] == 512

    def test_context_length_error(self):
        """ContextLengthError should include token counts."""
        error = ContextLengthError(
            "Context too long",
            details={"max_tokens": 4096, "current_tokens": 5000}
        )
        assert error.details["max_tokens"] == 4096
        assert error.details["current_tokens"] == 5000


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
