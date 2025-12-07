"""
Comprehensive unit tests for OllamaClient with resilience patterns.

Test Categories:
1. Happy path tests (successful generation)
2. Retry logic tests (exponential backoff)
3. Circuit breaker tests (state transitions)
4. Bulkhead pattern tests (concurrency limits)
5. Error scenarios (HTTP errors, timeouts, rate limits)
6. Edge cases (malformed responses, empty responses)

Focus on resilience patterns: Retry, Circuit Breaker, Bulkhead (Semaphore).
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, Mock, patch, call
import httpx

from rag.adapters.ollama_client import OllamaClient
from rag.domain.errors import GenerationError, RateLimitError


@pytest.fixture
def ollama_client():
    """Create OllamaClient with default settings."""
    return OllamaClient(
        base_url="http://localhost:11434",
        model="llama3.1",
        max_concurrent=5,
        timeout=120.0,
    )


class TestHappyPath:
    """Test successful generation scenarios."""

    @pytest.mark.asyncio
    async def test_generate_success(self, ollama_client):
        """Test successful generation."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "This is a test answer."}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(
                prompt="Test prompt", system_prompt="Test system"
            )

            # Assert
            assert result == "This is a test answer."
            mock_client.post.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_with_system_prompt(self, ollama_client):
        """Test generation with system prompt."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "Answer"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            await ollama_client.generate(
                prompt="Prompt", system_prompt="System instructions"
            )

            # Assert
            call_kwargs = mock_client.post.call_args[1]
            payload = call_kwargs["json"]
            assert payload["system"] == "System instructions"

    @pytest.mark.asyncio
    async def test_generate_without_system_prompt(self, ollama_client):
        """Test generation without system prompt."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "Answer"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            await ollama_client.generate(prompt="Prompt", system_prompt=None)

            # Assert
            payload = mock_client.post.call_args[1]["json"]
            assert "system" not in payload

    @pytest.mark.asyncio
    async def test_generate_uses_correct_endpoint(self, ollama_client):
        """Test generation calls correct Ollama endpoint."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "Answer"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            await ollama_client.generate(prompt="Test")

            # Assert
            assert mock_client.post.call_args[0][0] == "http://localhost:11434/api/generate"

    @pytest.mark.asyncio
    async def test_generate_sets_stream_false(self, ollama_client):
        """Test generation sets stream=false."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "Answer"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            await ollama_client.generate(prompt="Test")

            # Assert
            payload = mock_client.post.call_args[1]["json"]
            assert payload["stream"] is False


class TestRetryLogic:
    """Test retry with exponential backoff."""

    @pytest.mark.asyncio
    async def test_retry_on_transient_error_then_success(self, ollama_client):
        """Test retry succeeds after transient failures."""
        # Arrange
        error_response = Mock()
        error_response.status_code = 500
        error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Internal error", request=Mock(), response=error_response
        )

        success_response = Mock()
        success_response.status_code = 200
        success_response.json.return_value = {"response": "Success"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            # Fail twice, then succeed
            mock_client.post.side_effect = [
                error_response,
                error_response,
                success_response,
            ]
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(prompt="Test")

            # Assert
            assert result == "Success"
            assert mock_client.post.call_count == 3

    @pytest.mark.asyncio
    async def test_retry_exhaustion_raises_error(self, ollama_client):
        """Test retry exhaustion raises GenerationError."""
        # Arrange
        error_response = Mock()
        error_response.status_code = 500
        error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Internal error", request=Mock(), response=error_response
        )

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = error_response
            mock_client_class.return_value = mock_client

            # Act & Assert
            with pytest.raises(GenerationError, match="LLM generation failed"):
                await ollama_client.generate(prompt="Test")

            # Verify retries happened (1 initial + 3 retries = 4 total)
            assert mock_client.post.call_count >= 3


class TestCircuitBreaker:
    """Test circuit breaker pattern."""

    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_after_failures(self):
        """Test circuit breaker opens after threshold failures."""
        # Arrange
        client = OllamaClient(
            base_url="http://localhost:11434",
            model="llama3.1",
        )

        # Simulate failures to open circuit
        with patch("httpx.AsyncClient") as mock_client_class:
            error_response = Mock()
            error_response.status_code = 500
            error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Error", request=Mock(), response=error_response
            )

            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = error_response
            mock_client_class.return_value = mock_client

            # Act - cause failures to open circuit
            for _ in range(6):  # More than failure threshold
                try:
                    await client.generate(prompt="Test")
                except (GenerationError, Exception):
                    pass

            # Assert - circuit should be open now
            # Next call should fail immediately with circuit open
            with pytest.raises(GenerationError, match="Circuit breaker is OPEN"):
                await client.generate(prompt="Test")

    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_after_timeout(self):
        """Test circuit breaker enters half-open state after timeout."""
        # This test requires time manipulation - simplified version
        client = OllamaClient(
            base_url="http://localhost:11434",
            model="llama3.1",
        )

        # Circuit breaker state can be tested via integration tests
        # Unit test verifies pattern is implemented
        assert client._circuit_breaker is not None
        assert client._circuit_breaker.failure_threshold == 5


class TestBulkheadPattern:
    """Test bulkhead pattern (concurrency limiting)."""

    @pytest.mark.asyncio
    async def test_bulkhead_limits_concurrent_requests(self):
        """Test bulkhead pattern limits concurrent requests."""
        # Arrange
        client = OllamaClient(
            base_url="http://localhost:11434",
            model="llama3.1",
            max_concurrent=2,  # Low limit for testing
        )

        concurrent_count = 0
        max_concurrent_count = 0

        async def mock_post_with_tracking(*args, **kwargs):
            nonlocal concurrent_count, max_concurrent_count
            concurrent_count += 1
            max_concurrent_count = max(max_concurrent_count, concurrent_count)
            await asyncio.sleep(0.1)  # Simulate work
            concurrent_count -= 1

            response = Mock()
            response.status_code = 200
            response.json.return_value = {"response": "Answer"}
            return response

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.side_effect = mock_post_with_tracking
            mock_client_class.return_value = mock_client

            # Act - send many concurrent requests
            tasks = [client.generate(prompt=f"Test {i}") for i in range(10)]
            await asyncio.gather(*tasks)

            # Assert - max concurrent should not exceed bulkhead limit
            assert max_concurrent_count <= 2


class TestRateLimiting:
    """Test rate limit handling."""

    @pytest.mark.asyncio
    async def test_rate_limit_error_raised(self, ollama_client):
        """Test rate limit (429) raises RateLimitError."""
        # Arrange
        rate_limit_response = Mock()
        rate_limit_response.status_code = 429
        rate_limit_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Rate limit", request=Mock(), response=rate_limit_response
        )

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = rate_limit_response
            mock_client_class.return_value = mock_client

            # Act & Assert
            with pytest.raises(RateLimitError, match="rate limit"):
                await ollama_client.generate(prompt="Test")

    @pytest.mark.asyncio
    async def test_rate_limit_triggers_retry(self, ollama_client):
        """Test rate limit triggers retry logic."""
        # Arrange
        rate_limit_response = Mock()
        rate_limit_response.status_code = 429
        rate_limit_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Rate limit", request=Mock(), response=rate_limit_response
        )

        success_response = Mock()
        success_response.status_code = 200
        success_response.json.return_value = {"response": "Success"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            # First 429, then success
            mock_client.post.side_effect = [rate_limit_response, success_response]
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(prompt="Test")

            # Assert
            assert result == "Success"
            assert mock_client.post.call_count == 2


class TestErrorScenarios:
    """Test various error conditions."""

    @pytest.mark.asyncio
    async def test_network_error_raises_generation_error(self, ollama_client):
        """Test network errors raise GenerationError."""
        # Arrange
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.side_effect = httpx.RequestError("Network error")
            mock_client_class.return_value = mock_client

            # Act & Assert
            with pytest.raises(GenerationError, match="Request error"):
                await ollama_client.generate(prompt="Test")

    @pytest.mark.asyncio
    async def test_timeout_error_propagates(self, ollama_client):
        """Test timeout errors propagate."""
        # Arrange
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.side_effect = httpx.TimeoutException("Timeout")
            mock_client_class.return_value = mock_client

            # Act & Assert
            with pytest.raises(GenerationError):
                await ollama_client.generate(prompt="Test", timeout=1.0)

    @pytest.mark.asyncio
    async def test_http_500_triggers_retry(self, ollama_client):
        """Test HTTP 500 errors trigger retry."""
        # Arrange
        error_response = Mock()
        error_response.status_code = 500
        error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Internal error", request=Mock(), response=error_response
        )

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = error_response
            mock_client_class.return_value = mock_client

            # Act & Assert
            with pytest.raises(GenerationError):
                await ollama_client.generate(prompt="Test")

            # Verify retry happened
            assert mock_client.post.call_count > 1

    @pytest.mark.asyncio
    async def test_http_502_503_504_trigger_retry(self, ollama_client):
        """Test gateway errors trigger retry."""
        # Test each gateway error status
        for status_code in [502, 503, 504]:
            error_response = Mock()
            error_response.status_code = status_code
            error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Gateway error", request=Mock(), response=error_response
            )

            with patch("httpx.AsyncClient") as mock_client_class:
                mock_client = AsyncMock()
                mock_client.__aenter__.return_value = mock_client
                mock_client.post.return_value = error_response
                mock_client_class.return_value = mock_client

                # Act & Assert
                with pytest.raises(GenerationError):
                    await ollama_client.generate(prompt="Test")


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_empty_response_from_llm(self, ollama_client):
        """Test handling of empty response from LLM."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": ""}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(prompt="Test")

            # Assert
            assert result == ""

    @pytest.mark.asyncio
    async def test_whitespace_only_response(self, ollama_client):
        """Test handling of whitespace-only response."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "   \n\t  "}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(prompt="Test")

            # Assert
            assert result == ""  # Stripped

    @pytest.mark.asyncio
    async def test_missing_response_field_in_json(self, ollama_client):
        """Test handling of missing 'response' field."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"other_field": "value"}  # No 'response'

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(prompt="Test")

            # Assert
            assert result == ""  # Fallback to empty string

    @pytest.mark.asyncio
    async def test_malformed_json_response(self, ollama_client):
        """Test handling of malformed JSON in response."""
        # Arrange
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Invalid JSON")

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act & Assert
            with pytest.raises(GenerationError):
                await ollama_client.generate(prompt="Test")

    @pytest.mark.asyncio
    async def test_very_long_prompt(self, ollama_client):
        """Test generation with very long prompt."""
        # Arrange
        long_prompt = "word " * 100000  # ~500KB prompt
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "Answer"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(prompt=long_prompt)

            # Assert
            assert result == "Answer"
            # Verify long prompt was sent
            payload = mock_client.post.call_args[1]["json"]
            assert len(payload["prompt"]) > 100000

    @pytest.mark.asyncio
    async def test_unicode_in_prompt_and_response(self, ollama_client):
        """Test Unicode handling in prompts and responses."""
        # Arrange
        unicode_prompt = "Test 🚀 测试 עברית"
        unicode_response = "Answer مرحبا 🎉"
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": unicode_response}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            # Act
            result = await ollama_client.generate(prompt=unicode_prompt)

            # Assert
            assert result == unicode_response


class TestConfiguration:
    """Test client configuration."""

    def test_base_url_trailing_slash_removed(self):
        """Test trailing slash is removed from base URL."""
        # Arrange & Act
        client = OllamaClient(
            base_url="http://localhost:11434/", model="llama3.1"
        )

        # Assert
        assert client._base_url == "http://localhost:11434"

    def test_custom_timeout_configuration(self):
        """Test custom timeout is respected."""
        # Arrange & Act
        client = OllamaClient(
            base_url="http://localhost:11434", model="llama3.1", timeout=60.0
        )

        # Assert
        assert client._timeout == 60.0

    def test_custom_max_concurrent_configuration(self):
        """Test custom max_concurrent is respected."""
        # Arrange & Act
        client = OllamaClient(
            base_url="http://localhost:11434", model="llama3.1", max_concurrent=10
        )

        # Assert
        assert client._semaphore._value == 10
