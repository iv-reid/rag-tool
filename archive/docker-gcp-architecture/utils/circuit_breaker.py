"""
Circuit Breaker implementation for fault tolerance.

This module implements the Circuit Breaker pattern to prevent cascading failures
when calling external services. The circuit breaker tracks failures and can
automatically "open" to prevent further calls when a failure threshold is reached.

States:
- CLOSED: Normal operation, requests pass through
- OPEN: Too many failures, requests fail immediately
- HALF_OPEN: Testing if service has recovered

Thread-safe implementation suitable for concurrent access.
"""

import functools
import threading
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional, TypeVar, Tuple, Any

F = TypeVar('F', bound=Callable)


# ============================================================================
# Pure Data Types (Immutable State Representation)
# ============================================================================

class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"       # Normal operation
    OPEN = "open"           # Failing, reject requests
    HALF_OPEN = "half_open" # Testing recovery


@dataclass(frozen=True)
class CircuitBreakerConfig:
    """
    Immutable configuration for circuit breaker behavior.

    Attributes:
        failure_threshold: Number of failures before opening circuit
        success_threshold: Number of successes in HALF_OPEN before closing
        timeout: Seconds to wait in OPEN state before trying HALF_OPEN
        expected_exception: Exception type that counts as a failure
    """
    failure_threshold: int = 5
    success_threshold: int = 2
    timeout: float = 60.0
    expected_exception: Tuple[type, ...] = (Exception,)

    def __post_init__(self):
        """Validate configuration values."""
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if self.success_threshold < 1:
            raise ValueError("success_threshold must be >= 1")
        if self.timeout < 0:
            raise ValueError("timeout must be >= 0")


@dataclass(frozen=True)
class CircuitBreakerMetrics:
    """
    Immutable snapshot of circuit breaker metrics.

    This is a pure data structure with no behavior, suitable for
    monitoring and observability.
    """
    state: CircuitState
    failure_count: int
    success_count: int
    last_failure_time: Optional[float]
    last_state_change_time: float
    total_calls: int
    total_failures: int
    total_successes: int


# ============================================================================
# Pure State Transition Functions
# ============================================================================

def should_attempt_reset(
    state: CircuitState,
    last_failure_time: Optional[float],
    timeout: float,
    current_time: float
) -> bool:
    """
    Determine if circuit should attempt to reset from OPEN to HALF_OPEN.

    Pure function with no side effects.

    Args:
        state: Current circuit state
        last_failure_time: Timestamp of last failure (None if no failures)
        timeout: Timeout duration in seconds
        current_time: Current timestamp

    Returns:
        True if should attempt reset, False otherwise
    """
    if state != CircuitState.OPEN:
        return False

    if last_failure_time is None:
        return False

    elapsed = current_time - last_failure_time
    return elapsed >= timeout


def calculate_next_state(
    current_state: CircuitState,
    failure_count: int,
    success_count: int,
    config: CircuitBreakerConfig,
    is_success: bool
) -> Tuple[CircuitState, int, int]:
    """
    Calculate next circuit breaker state based on operation result.

    Pure function that implements state machine logic without side effects.

    Args:
        current_state: Current state
        failure_count: Current failure count
        success_count: Current success count
        config: Circuit breaker configuration
        is_success: Whether the last operation succeeded

    Returns:
        Tuple of (next_state, new_failure_count, new_success_count)
    """
    if current_state == CircuitState.CLOSED:
        if is_success:
            # Reset failure count on success
            return CircuitState.CLOSED, 0, success_count + 1
        else:
            new_failure_count = failure_count + 1
            if new_failure_count >= config.failure_threshold:
                # Open circuit due to too many failures
                return CircuitState.OPEN, new_failure_count, success_count
            else:
                return CircuitState.CLOSED, new_failure_count, success_count

    elif current_state == CircuitState.OPEN:
        # In OPEN state, we don't execute operations, so this shouldn't be called
        # But if it is, stay OPEN
        return CircuitState.OPEN, failure_count, success_count

    elif current_state == CircuitState.HALF_OPEN:
        if is_success:
            new_success_count = success_count + 1
            if new_success_count >= config.success_threshold:
                # Close circuit, service has recovered
                return CircuitState.CLOSED, 0, 0
            else:
                # Stay in HALF_OPEN, need more successes
                return CircuitState.HALF_OPEN, failure_count, new_success_count
        else:
            # Failure in HALF_OPEN, reopen circuit
            return CircuitState.OPEN, failure_count + 1, 0

    return current_state, failure_count, success_count


# ============================================================================
# Circuit Breaker Exception
# ============================================================================

class CircuitBreakerError(Exception):
    """Raised when circuit breaker is OPEN and rejects a call."""

    def __init__(self, message: str, metrics: CircuitBreakerMetrics):
        super().__init__(message)
        self.metrics = metrics


# ============================================================================
# Circuit Breaker Implementation (Effectful Shell)
# ============================================================================

class CircuitBreaker:
    """
    Thread-safe circuit breaker implementation.

    This class maintains mutable state but uses pure functions for
    state transitions. All state mutations are protected by locks.

    Example:
        ```python
        breaker = CircuitBreaker(
            failure_threshold=5,
            timeout=60.0
        )

        @breaker
        def call_external_service():
            response = requests.get("https://api.example.com/data")
            response.raise_for_status()
            return response.json()

        # Or use as context manager:
        with breaker:
            result = call_external_service()
        ```
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        success_threshold: int = 2,
        timeout: float = 60.0,
        expected_exception: Tuple[type, ...] = (Exception,),
        name: Optional[str] = None
    ):
        """
        Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            success_threshold: Number of successes in HALF_OPEN before closing
            timeout: Seconds to wait in OPEN state before trying HALF_OPEN
            expected_exception: Exception types that count as failures
            name: Optional name for identification
        """
        self.config = CircuitBreakerConfig(
            failure_threshold=failure_threshold,
            success_threshold=success_threshold,
            timeout=timeout,
            expected_exception=expected_exception
        )
        self.name = name or f"CircuitBreaker-{id(self)}"

        # Mutable state (protected by lock)
        self._lock = threading.RLock()
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None
        self._last_state_change_time = time.time()

        # Metrics (protected by lock)
        self._total_calls = 0
        self._total_failures = 0
        self._total_successes = 0

    def get_metrics(self) -> CircuitBreakerMetrics:
        """
        Get current metrics snapshot.

        Returns:
            Immutable metrics snapshot
        """
        with self._lock:
            return CircuitBreakerMetrics(
                state=self._state,
                failure_count=self._failure_count,
                success_count=self._success_count,
                last_failure_time=self._last_failure_time,
                last_state_change_time=self._last_state_change_time,
                total_calls=self._total_calls,
                total_failures=self._total_failures,
                total_successes=self._total_successes
            )

    def _attempt_reset(self) -> None:
        """Attempt to reset circuit from OPEN to HALF_OPEN if timeout elapsed."""
        current_time = time.time()

        with self._lock:
            if should_attempt_reset(
                self._state,
                self._last_failure_time,
                self.config.timeout,
                current_time
            ):
                self._state = CircuitState.HALF_OPEN
                self._success_count = 0
                self._last_state_change_time = current_time

    def _before_call(self) -> None:
        """
        Check circuit state before making a call.

        Raises:
            CircuitBreakerError: If circuit is OPEN
        """
        self._attempt_reset()

        with self._lock:
            self._total_calls += 1

            if self._state == CircuitState.OPEN:
                raise CircuitBreakerError(
                    f"Circuit breaker '{self.name}' is OPEN",
                    self.get_metrics()
                )

    def _after_call(self, success: bool, exception: Optional[Exception] = None) -> None:
        """
        Update circuit state after a call completes.

        Args:
            success: Whether the call succeeded
            exception: Exception if call failed
        """
        current_time = time.time()

        with self._lock:
            # Update metrics
            if success:
                self._total_successes += 1
            else:
                self._total_failures += 1
                self._last_failure_time = current_time

            # Calculate next state using pure function
            next_state, next_failure_count, next_success_count = calculate_next_state(
                self._state,
                self._failure_count,
                self._success_count,
                self.config,
                success
            )

            # Update state if changed
            if next_state != self._state:
                self._last_state_change_time = current_time

            self._state = next_state
            self._failure_count = next_failure_count
            self._success_count = next_success_count

    def call(self, func: Callable[..., Any], *args, **kwargs) -> Any:
        """
        Execute a function with circuit breaker protection.

        Args:
            func: Function to call
            *args: Positional arguments
            **kwargs: Keyword arguments

        Returns:
            Function result

        Raises:
            CircuitBreakerError: If circuit is OPEN
            Exception: If function raises an exception
        """
        self._before_call()

        try:
            result = func(*args, **kwargs)
            self._after_call(success=True)
            return result
        except self.config.expected_exception as e:
            self._after_call(success=False, exception=e)
            raise

    def __call__(self, func: F) -> F:
        """
        Use circuit breaker as a decorator.

        Args:
            func: Function to decorate

        Returns:
            Decorated function
        """
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            return self.call(func, *args, **kwargs)

        return wrapper  # type: ignore

    def __enter__(self):
        """Context manager entry."""
        self._before_call()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        if exc_type is None:
            self._after_call(success=True)
        elif isinstance(exc_val, self.config.expected_exception):
            self._after_call(success=False, exception=exc_val)
        # Don't suppress exceptions
        return False


# ============================================================================
# Convenience Function
# ============================================================================

def circuit_breaker(
    failure_threshold: int = 5,
    success_threshold: int = 2,
    timeout: float = 60.0,
    expected_exception: Tuple[type, ...] = (Exception,),
    name: Optional[str] = None
) -> Callable[[F], F]:
    """
    Decorator factory for creating circuit breaker decorators.

    This is a convenience function that creates a new CircuitBreaker
    instance and returns it as a decorator.

    Args:
        failure_threshold: Number of failures before opening circuit
        success_threshold: Number of successes in HALF_OPEN before closing
        timeout: Seconds to wait in OPEN state before trying HALF_OPEN
        expected_exception: Exception types that count as failures
        name: Optional name for identification

    Returns:
        Decorator function

    Example:
        ```python
        @circuit_breaker(
            failure_threshold=3,
            timeout=30.0,
            expected_exception=(requests.RequestException,)
        )
        def fetch_data(url: str) -> dict:
            response = requests.get(url)
            response.raise_for_status()
            return response.json()
        ```
    """
    breaker = CircuitBreaker(
        failure_threshold=failure_threshold,
        success_threshold=success_threshold,
        timeout=timeout,
        expected_exception=expected_exception,
        name=name
    )
    return breaker
