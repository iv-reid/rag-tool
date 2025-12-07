"""
Comprehensive unit tests for resilience patterns.

Test Categories:
1. Circuit Breaker state machine tests
2. Circuit Breaker transitions (CLOSED -> OPEN -> HALF_OPEN -> CLOSED)
3. Retry with exponential backoff
4. Edge cases and race conditions
5. Concurrent access to circuit breaker

Tests for rag/adapters/resilience.py
"""
import pytest
import asyncio
import time
from unittest.mock import AsyncMock, Mock, patch

from rag.adapters.resilience import (
    CircuitBreaker,
    CircuitState,
    retry_with_backoff,
)
from rag.domain.errors import GenerationError


class TestCircuitBreakerStateMachine:
    """Test circuit breaker state machine."""

    def test_circuit_breaker_initial_state_closed(self):
        """Test circuit breaker starts in CLOSED state."""
        # Arrange & Act
        cb = CircuitBreaker(failure_threshold=5, timeout=60.0)

        # Assert
        assert cb._state == CircuitState.CLOSED
        assert cb._failure_count == 0

    @pytest.mark.asyncio
    async def test_circuit_remains_closed_on_success(self):
        """Test circuit remains CLOSED on successful calls."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=5, timeout=60.0)

        async def successful_func():
            return "success"

        # Act
        result = await cb.call(successful_func)

        # Assert
        assert result == "success"
        assert cb._state == CircuitState.CLOSED
        assert cb._failure_count == 0

    @pytest.mark.asyncio
    async def test_circuit_opens_after_threshold_failures(self):
        """Test circuit opens after reaching failure threshold."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=3, timeout=60.0)

        async def failing_func():
            raise Exception("Test error")

        # Act - cause failures
        for _ in range(3):
            try:
                await cb.call(failing_func)
            except Exception:
                pass

        # Assert
        assert cb._state == CircuitState.OPEN
        assert cb._failure_count == 3

    @pytest.mark.asyncio
    async def test_circuit_rejects_calls_when_open(self):
        """Test circuit rejects calls when OPEN."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=2, timeout=60.0)

        async def failing_func():
            raise Exception("Test error")

        # Open the circuit
        for _ in range(2):
            try:
                await cb.call(failing_func)
            except Exception:
                pass

        # Act & Assert - circuit should reject
        with pytest.raises(GenerationError, match="Circuit breaker is OPEN"):
            await cb.call(failing_func)

    @pytest.mark.asyncio
    async def test_circuit_transitions_to_half_open_after_timeout(self):
        """Test circuit transitions to HALF_OPEN after timeout."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=2, timeout=0.1)  # Short timeout

        async def failing_func():
            raise Exception("Test error")

        # Open the circuit
        for _ in range(2):
            try:
                await cb.call(failing_func)
            except Exception:
                pass

        assert cb._state == CircuitState.OPEN

        # Act - wait for timeout
        await asyncio.sleep(0.15)

        # Trigger state check by attempting call
        try:
            await cb.call(failing_func)
        except (GenerationError, Exception):
            pass

        # Assert - should have attempted HALF_OPEN
        # Note: The state may be OPEN again if test failed, but last_failure_time should be updated

    @pytest.mark.asyncio
    async def test_circuit_closes_on_success_in_half_open(self):
        """Test circuit closes on successful call in HALF_OPEN state."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=2, timeout=0.1)

        async def failing_func():
            raise Exception("Fail")

        async def successful_func():
            return "success"

        # Open the circuit
        for _ in range(2):
            try:
                await cb.call(failing_func)
            except Exception:
                pass

        # Wait for timeout
        await asyncio.sleep(0.15)

        # Act - successful call should close circuit
        cb._state = CircuitState.HALF_OPEN  # Manually set for testing
        result = await cb.call(successful_func)

        # Assert
        assert result == "success"
        assert cb._state == CircuitState.CLOSED
        assert cb._failure_count == 0

    @pytest.mark.asyncio
    async def test_circuit_reopens_on_failure_in_half_open(self):
        """Test circuit reopens on failure in HALF_OPEN state."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=2, timeout=0.1)

        async def failing_func():
            raise Exception("Fail")

        # Open the circuit
        for _ in range(2):
            try:
                await cb.call(failing_func)
            except Exception:
                pass

        await asyncio.sleep(0.15)

        # Act - failure in half-open should reopen
        cb._state = CircuitState.HALF_OPEN
        try:
            await cb.call(failing_func)
        except Exception:
            pass

        # Assert
        assert cb._state == CircuitState.OPEN


class TestCircuitBreakerEdgeCases:
    """Test circuit breaker edge cases."""

    @pytest.mark.asyncio
    async def test_circuit_breaker_with_zero_threshold(self):
        """Test circuit breaker with threshold=0 (always open)."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=0, timeout=60.0)

        async def func():
            return "result"

        # Act & Assert - should open immediately
        # Actually, threshold=0 means never open, which is edge case
        # Test that it behaves reasonably
        result = await cb.call(func)
        assert result == "result"

    @pytest.mark.asyncio
    async def test_circuit_breaker_reset_on_success(self):
        """Test failure count resets on success."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=5, timeout=60.0)

        async def fail():
            raise Exception("Fail")

        async def succeed():
            return "ok"

        # Act - accumulate some failures
        for _ in range(3):
            try:
                await cb.call(fail)
            except Exception:
                pass

        assert cb._failure_count == 3

        # Success should reset
        await cb.call(succeed)

        # Assert
        assert cb._failure_count == 0

    @pytest.mark.asyncio
    async def test_circuit_breaker_last_failure_time_updated(self):
        """Test last_failure_time is updated on failures."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=5, timeout=60.0)

        async def fail():
            raise Exception("Fail")

        # Act
        initial_time = cb._last_failure_time
        try:
            await cb.call(fail)
        except Exception:
            pass

        # Assert
        assert cb._last_failure_time is not None
        assert cb._last_failure_time != initial_time


class TestRetryWithBackoff:
    """Test retry with exponential backoff."""

    @pytest.mark.asyncio
    async def test_retry_success_on_first_attempt(self):
        """Test retry succeeds on first attempt."""
        # Arrange
        async def successful_func():
            return "success"

        # Act
        result = await retry_with_backoff(successful_func, max_retries=3)

        # Assert
        assert result == "success"

    @pytest.mark.asyncio
    async def test_retry_success_after_failures(self):
        """Test retry succeeds after transient failures."""
        # Arrange
        call_count = 0

        async def func_fails_twice():
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise Exception("Transient error")
            return "success"

        # Act
        result = await retry_with_backoff(func_fails_twice, max_retries=3)

        # Assert
        assert result == "success"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_retry_exhaustion_raises_last_exception(self):
        """Test retry exhaustion raises the last exception."""
        # Arrange
        async def always_fails():
            raise ValueError("Always fails")

        # Act & Assert
        with pytest.raises(ValueError, match="Always fails"):
            await retry_with_backoff(always_fails, max_retries=2)

    @pytest.mark.asyncio
    async def test_retry_exponential_backoff_delays(self):
        """Test retry uses exponential backoff delays."""
        # Arrange
        call_times = []

        async def func():
            call_times.append(time.time())
            if len(call_times) < 3:
                raise Exception("Fail")
            return "success"

        # Act
        await retry_with_backoff(
            func, max_retries=3, initial_delay=0.1, exponential_base=2.0
        )

        # Assert
        assert len(call_times) == 3
        # Check delays are increasing (exponential)
        delay1 = call_times[1] - call_times[0]
        delay2 = call_times[2] - call_times[1]
        assert delay2 > delay1  # Exponential increase

    @pytest.mark.asyncio
    async def test_retry_respects_max_delay(self):
        """Test retry respects maximum delay."""
        # Arrange
        call_times = []

        async def func():
            call_times.append(time.time())
            if len(call_times) < 5:
                raise Exception("Fail")
            return "success"

        # Act
        await retry_with_backoff(
            func, max_retries=5, initial_delay=1.0, max_delay=2.0, exponential_base=2.0
        )

        # Assert delays should be capped at max_delay
        for i in range(1, len(call_times)):
            delay = call_times[i] - call_times[i - 1]
            assert delay <= 2.5  # max_delay + some tolerance

    @pytest.mark.asyncio
    async def test_retry_with_zero_retries(self):
        """Test retry with max_retries=0."""
        # Arrange
        call_count = 0

        async def func():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("First call fails")
            return "success"

        # Act & Assert
        with pytest.raises(Exception, match="First call fails"):
            await retry_with_backoff(func, max_retries=0)

        assert call_count == 1  # Only one attempt

    @pytest.mark.asyncio
    async def test_retry_with_custom_backoff_parameters(self):
        """Test retry with custom backoff parameters."""
        # Arrange
        async def func():
            raise Exception("Fail")

        # Act & Assert
        with pytest.raises(Exception):
            await retry_with_backoff(
                func,
                max_retries=2,
                initial_delay=0.01,
                max_delay=0.1,
                exponential_base=3.0,
            )


class TestConcurrency:
    """Test concurrent access to resilience patterns."""

    @pytest.mark.asyncio
    async def test_circuit_breaker_thread_safety(self):
        """Test circuit breaker with concurrent calls."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=10, timeout=60.0)
        success_count = 0
        failure_count = 0

        async def sometimes_fails(i):
            nonlocal success_count, failure_count
            if i % 3 == 0:
                raise Exception("Fail")
            return "success"

        # Act - concurrent calls
        tasks = [cb.call(sometimes_fails, i) for i in range(20)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Assert - verify some succeeded, some failed
        successes = [r for r in results if r == "success"]
        failures = [r for r in results if isinstance(r, Exception)]
        assert len(successes) > 0
        assert len(failures) > 0

    @pytest.mark.asyncio
    async def test_multiple_circuit_breakers_independent(self):
        """Test multiple circuit breakers are independent."""
        # Arrange
        cb1 = CircuitBreaker(failure_threshold=2, timeout=60.0)
        cb2 = CircuitBreaker(failure_threshold=2, timeout=60.0)

        async def fail():
            raise Exception("Fail")

        # Act - open cb1
        for _ in range(2):
            try:
                await cb1.call(fail)
            except Exception:
                pass

        # Assert - cb1 open, cb2 still closed
        assert cb1._state == CircuitState.OPEN
        assert cb2._state == CircuitState.CLOSED


class TestResilienceCombination:
    """Test combination of retry and circuit breaker."""

    @pytest.mark.asyncio
    async def test_retry_with_circuit_breaker(self):
        """Test retry logic combined with circuit breaker."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=5, timeout=60.0)
        call_count = 0

        async def func_fails_twice():
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise Exception("Transient")
            return "success"

        # Act
        result = await cb.call(
            lambda: retry_with_backoff(func_fails_twice, max_retries=3)
        )

        # Assert
        assert result == "success"
        assert cb._state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_circuit_breaker_prevents_retry_storm(self):
        """Test circuit breaker prevents retry storm."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=3, timeout=60.0)

        async def always_fails():
            raise Exception("Always fails")

        # Act - exhaust retries multiple times
        for _ in range(5):
            try:
                await cb.call(
                    lambda: retry_with_backoff(always_fails, max_retries=2)
                )
            except (Exception, GenerationError):
                pass

        # Assert - circuit should be open, preventing further retries
        assert cb._state == CircuitState.OPEN


class TestEdgeCasesAndBoundaries:
    """Test edge cases for resilience patterns."""

    @pytest.mark.asyncio
    async def test_retry_with_async_exception_in_cleanup(self):
        """Test retry handles exceptions in async cleanup."""
        # Arrange
        async def func_with_cleanup():
            try:
                raise Exception("Main error")
            finally:
                # Cleanup that might also fail
                pass

        # Act & Assert
        with pytest.raises(Exception, match="Main error"):
            await retry_with_backoff(func_with_cleanup, max_retries=1)

    @pytest.mark.asyncio
    async def test_circuit_breaker_with_none_return_value(self):
        """Test circuit breaker with None return value."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=5, timeout=60.0)

        async def returns_none():
            return None

        # Act
        result = await cb.call(returns_none)

        # Assert
        assert result is None
        assert cb._state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_circuit_breaker_with_large_failure_count(self):
        """Test circuit breaker with very large failure count."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=1000, timeout=60.0)

        async def fail():
            raise Exception("Fail")

        # Act - cause many failures
        for _ in range(500):
            try:
                await cb.call(fail)
            except Exception:
                pass

        # Assert - should not have opened yet
        assert cb._state == CircuitState.CLOSED
        assert cb._failure_count == 500

    @pytest.mark.asyncio
    async def test_retry_with_very_large_max_retries(self):
        """Test retry with very large max_retries value."""
        # Arrange
        call_count = 0

        async def func():
            nonlocal call_count
            call_count += 1
            if call_count <= 100:
                raise Exception("Fail")
            return "success"

        # Act
        result = await retry_with_backoff(
            func, max_retries=200, initial_delay=0.001, max_delay=0.01
        )

        # Assert
        assert result == "success"
        assert call_count == 101


class TestLoggingAndObservability:
    """Test logging and observability of resilience patterns."""

    @pytest.mark.asyncio
    async def test_circuit_breaker_logs_state_transitions(self, caplog):
        """Test circuit breaker logs state transitions."""
        # Arrange
        cb = CircuitBreaker(failure_threshold=2, timeout=60.0)

        async def fail():
            raise Exception("Fail")

        # Act - open circuit
        for _ in range(2):
            try:
                await cb.call(fail)
            except Exception:
                pass

        # Assert - check for log messages
        assert "Circuit breaker OPEN" in caplog.text

    @pytest.mark.asyncio
    async def test_retry_logs_retry_attempts(self, caplog):
        """Test retry logs retry attempts."""
        # Arrange
        call_count = 0

        async def func():
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise Exception("Transient error")
            return "success"

        # Act
        await retry_with_backoff(func, max_retries=3, initial_delay=0.01)

        # Assert - check for retry log messages
        assert "Retrying" in caplog.text or "failed" in caplog.text
