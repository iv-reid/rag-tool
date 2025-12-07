"""
Unit tests for circuit breaker implementation.

Tests the state machine logic and thread-safe circuit breaker.
"""

import time
import pytest
from unittest.mock import Mock

from utils.circuit_breaker import (
    CircuitState,
    CircuitBreakerConfig,
    CircuitBreakerMetrics,
    should_attempt_reset,
    calculate_next_state,
    CircuitBreaker,
    CircuitBreakerError,
    circuit_breaker
)


class TestCircuitBreakerConfig:
    """Test configuration dataclass."""

    def test_default_values(self):
        """Test default configuration values."""
        config = CircuitBreakerConfig()
        assert config.failure_threshold == 5
        assert config.success_threshold == 2
        assert config.timeout == 60.0
        assert config.expected_exception == (Exception,)

    def test_custom_values(self):
        """Test custom configuration values."""
        config = CircuitBreakerConfig(
            failure_threshold=3,
            success_threshold=1,
            timeout=30.0,
            expected_exception=(ValueError,)
        )
        assert config.failure_threshold == 3
        assert config.success_threshold == 1
        assert config.timeout == 30.0
        assert config.expected_exception == (ValueError,)

    def test_validation_failure_threshold(self):
        """Test validation of failure threshold."""
        with pytest.raises(ValueError, match="failure_threshold"):
            CircuitBreakerConfig(failure_threshold=0)

    def test_validation_success_threshold(self):
        """Test validation of success threshold."""
        with pytest.raises(ValueError, match="success_threshold"):
            CircuitBreakerConfig(success_threshold=0)

    def test_validation_timeout(self):
        """Test validation of timeout."""
        with pytest.raises(ValueError, match="timeout"):
            CircuitBreakerConfig(timeout=-1)


class TestShouldAttemptReset:
    """Test pure function for reset logic."""

    def test_no_reset_when_closed(self):
        """Test that CLOSED state doesn't attempt reset."""
        result = should_attempt_reset(
            CircuitState.CLOSED,
            last_failure_time=time.time(),
            timeout=60.0,
            current_time=time.time() + 100
        )
        assert result is False

    def test_no_reset_when_half_open(self):
        """Test that HALF_OPEN state doesn't attempt reset."""
        result = should_attempt_reset(
            CircuitState.HALF_OPEN,
            last_failure_time=time.time(),
            timeout=60.0,
            current_time=time.time() + 100
        )
        assert result is False

    def test_no_reset_when_timeout_not_elapsed(self):
        """Test that reset doesn't happen before timeout."""
        now = time.time()
        result = should_attempt_reset(
            CircuitState.OPEN,
            last_failure_time=now,
            timeout=60.0,
            current_time=now + 30  # Only 30 seconds elapsed
        )
        assert result is False

    def test_reset_when_timeout_elapsed(self):
        """Test that reset happens after timeout."""
        now = time.time()
        result = should_attempt_reset(
            CircuitState.OPEN,
            last_failure_time=now,
            timeout=60.0,
            current_time=now + 61  # 61 seconds elapsed
        )
        assert result is True

    def test_no_reset_when_no_failure_time(self):
        """Test that reset doesn't happen if no failure time."""
        result = should_attempt_reset(
            CircuitState.OPEN,
            last_failure_time=None,
            timeout=60.0,
            current_time=time.time()
        )
        assert result is False


class TestCalculateNextState:
    """Test pure state transition function."""

    def test_closed_success_stays_closed(self):
        """Test that success in CLOSED state stays CLOSED."""
        config = CircuitBreakerConfig(failure_threshold=3)
        state, failures, successes = calculate_next_state(
            CircuitState.CLOSED,
            failure_count=2,
            success_count=0,
            config=config,
            is_success=True
        )
        assert state == CircuitState.CLOSED
        assert failures == 0  # Reset on success
        assert successes == 1

    def test_closed_failure_stays_closed(self):
        """Test that failure below threshold stays CLOSED."""
        config = CircuitBreakerConfig(failure_threshold=3)
        state, failures, successes = calculate_next_state(
            CircuitState.CLOSED,
            failure_count=1,
            success_count=0,
            config=config,
            is_success=False
        )
        assert state == CircuitState.CLOSED
        assert failures == 2
        assert successes == 0

    def test_closed_failure_opens_circuit(self):
        """Test that failure at threshold opens circuit."""
        config = CircuitBreakerConfig(failure_threshold=3)
        state, failures, successes = calculate_next_state(
            CircuitState.CLOSED,
            failure_count=2,
            success_count=0,
            config=config,
            is_success=False
        )
        assert state == CircuitState.OPEN
        assert failures == 3

    def test_half_open_success_stays_half_open(self):
        """Test that success below threshold in HALF_OPEN stays HALF_OPEN."""
        config = CircuitBreakerConfig(success_threshold=2)
        state, failures, successes = calculate_next_state(
            CircuitState.HALF_OPEN,
            failure_count=0,
            success_count=0,
            config=config,
            is_success=True
        )
        assert state == CircuitState.HALF_OPEN
        assert successes == 1

    def test_half_open_success_closes_circuit(self):
        """Test that success at threshold in HALF_OPEN closes circuit."""
        config = CircuitBreakerConfig(success_threshold=2)
        state, failures, successes = calculate_next_state(
            CircuitState.HALF_OPEN,
            failure_count=0,
            success_count=1,
            config=config,
            is_success=True
        )
        assert state == CircuitState.CLOSED
        assert failures == 0
        assert successes == 0  # Reset counters

    def test_half_open_failure_reopens_circuit(self):
        """Test that failure in HALF_OPEN reopens circuit."""
        config = CircuitBreakerConfig()
        state, failures, successes = calculate_next_state(
            CircuitState.HALF_OPEN,
            failure_count=5,
            success_count=1,
            config=config,
            is_success=False
        )
        assert state == CircuitState.OPEN
        assert failures == 6
        assert successes == 0


class TestCircuitBreaker:
    """Test circuit breaker implementation."""

    def test_initial_state_is_closed(self):
        """Test that circuit starts in CLOSED state."""
        breaker = CircuitBreaker()
        metrics = breaker.get_metrics()
        assert metrics.state == CircuitState.CLOSED

    def test_successful_calls_stay_closed(self):
        """Test that successful calls keep circuit CLOSED."""
        breaker = CircuitBreaker(failure_threshold=3)

        for _ in range(5):
            result = breaker.call(lambda: "success")
            assert result == "success"

        metrics = breaker.get_metrics()
        assert metrics.state == CircuitState.CLOSED
        assert metrics.total_successes == 5
        assert metrics.total_failures == 0

    def test_opens_after_threshold_failures(self):
        """Test that circuit opens after threshold failures."""
        breaker = CircuitBreaker(failure_threshold=3, expected_exception=(ValueError,))

        # First 2 failures should keep circuit closed
        for _ in range(2):
            with pytest.raises(ValueError):
                breaker.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        metrics = breaker.get_metrics()
        assert metrics.state == CircuitState.CLOSED

        # Third failure should open circuit
        with pytest.raises(ValueError):
            breaker.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        metrics = breaker.get_metrics()
        assert metrics.state == CircuitState.OPEN
        assert metrics.total_failures == 3

    def test_rejects_calls_when_open(self):
        """Test that circuit rejects calls when OPEN."""
        breaker = CircuitBreaker(failure_threshold=2, expected_exception=(ValueError,))

        # Trigger failures to open circuit
        for _ in range(2):
            with pytest.raises(ValueError):
                breaker.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Next call should be rejected with CircuitBreakerError
        with pytest.raises(CircuitBreakerError) as exc_info:
            breaker.call(lambda: "should not execute")

        assert "OPEN" in str(exc_info.value)
        assert exc_info.value.metrics.state == CircuitState.OPEN

    def test_transitions_to_half_open_after_timeout(self):
        """Test transition from OPEN to HALF_OPEN after timeout."""
        breaker = CircuitBreaker(
            failure_threshold=2,
            timeout=0.1,  # Short timeout for testing
            expected_exception=(ValueError,)
        )

        # Open the circuit
        for _ in range(2):
            with pytest.raises(ValueError):
                breaker.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert breaker.get_metrics().state == CircuitState.OPEN

        # Wait for timeout
        time.sleep(0.15)

        # Next successful call should work (circuit is HALF_OPEN)
        result = breaker.call(lambda: "success")
        assert result == "success"
        assert breaker.get_metrics().state == CircuitState.HALF_OPEN

    def test_closes_after_success_threshold_in_half_open(self):
        """Test circuit closes after success threshold in HALF_OPEN."""
        breaker = CircuitBreaker(
            failure_threshold=2,
            success_threshold=2,
            timeout=0.1,
            expected_exception=(ValueError,)
        )

        # Open the circuit
        for _ in range(2):
            with pytest.raises(ValueError):
                breaker.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Wait and make successful calls
        time.sleep(0.15)

        # First success - should be HALF_OPEN
        breaker.call(lambda: "success")
        assert breaker.get_metrics().state == CircuitState.HALF_OPEN

        # Second success - should close circuit
        breaker.call(lambda: "success")
        assert breaker.get_metrics().state == CircuitState.CLOSED

    def test_decorator_usage(self):
        """Test using circuit breaker as decorator."""
        breaker = CircuitBreaker(failure_threshold=2, expected_exception=(ValueError,))

        @breaker
        def flaky_function(should_fail: bool):
            if should_fail:
                raise ValueError("fail")
            return "success"

        # Successful calls
        assert flaky_function(False) == "success"
        assert breaker.get_metrics().state == CircuitState.CLOSED

        # Failing calls
        with pytest.raises(ValueError):
            flaky_function(True)
        with pytest.raises(ValueError):
            flaky_function(True)

        # Circuit should be open
        assert breaker.get_metrics().state == CircuitState.OPEN

    def test_context_manager_usage(self):
        """Test using circuit breaker as context manager."""
        breaker = CircuitBreaker(failure_threshold=2, expected_exception=(ValueError,))

        # Successful usage
        with breaker:
            result = "success"

        assert result == "success"
        assert breaker.get_metrics().state == CircuitState.CLOSED

        # Failed usage
        for _ in range(2):
            with pytest.raises(ValueError):
                with breaker:
                    raise ValueError("fail")

        # Circuit should be open
        assert breaker.get_metrics().state == CircuitState.OPEN

    def test_metrics_tracking(self):
        """Test that metrics are tracked correctly."""
        breaker = CircuitBreaker(failure_threshold=3, expected_exception=(ValueError,))

        # Execute some calls
        breaker.call(lambda: "success")
        breaker.call(lambda: "success")

        try:
            breaker.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        except ValueError:
            pass

        metrics = breaker.get_metrics()
        assert metrics.total_calls == 3
        assert metrics.total_successes == 2
        assert metrics.total_failures == 1
        assert metrics.failure_count == 1
        assert metrics.last_failure_time is not None


class TestCircuitBreakerFactory:
    """Test circuit breaker factory function."""

    def test_creates_circuit_breaker(self):
        """Test that factory creates working circuit breaker."""
        @circuit_breaker(failure_threshold=2, expected_exception=(ValueError,))
        def test_func(should_fail: bool):
            if should_fail:
                raise ValueError("fail")
            return "success"

        # Should work normally
        assert test_func(False) == "success"

        # Should handle failures
        with pytest.raises(ValueError):
            test_func(True)
