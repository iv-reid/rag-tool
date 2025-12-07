"""
Retry utilities with exponential backoff.

This module provides pure functions for calculating backoff delays and
decorators for adding retry logic to both synchronous and asynchronous functions.

All retry logic follows functional-first principles:
- Pure function for backoff calculation (no side effects)
- Decorators that wrap functions while preserving their signatures
- Configurable behavior through parameters
- Explicit exception handling
"""

import asyncio
import functools
import random
import time
from typing import Callable, Type, TypeVar, Tuple, Union, Optional

# Type variables for generic function signatures
T = TypeVar('T')
F = TypeVar('F', bound=Callable)


# ============================================================================
# Pure Functions (No Side Effects)
# ============================================================================

def calculate_backoff_delay(
    attempt: int,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True
) -> float:
    """
    Calculate exponential backoff delay for a given attempt number.

    This is a pure function with no side effects - it always returns the same
    delay for the same inputs (except for optional jitter randomness).

    Args:
        attempt: The attempt number (0-indexed, so 0 is first retry)
        base_delay: Base delay in seconds
        max_delay: Maximum delay in seconds
        exponential_base: Base for exponential calculation (typically 2)
        jitter: If True, add random jitter to prevent thundering herd

    Returns:
        Delay in seconds (float)

    Examples:
        >>> calculate_backoff_delay(0, base_delay=1.0, jitter=False)
        1.0
        >>> calculate_backoff_delay(1, base_delay=1.0, jitter=False)
        2.0
        >>> calculate_backoff_delay(2, base_delay=1.0, jitter=False)
        4.0
        >>> calculate_backoff_delay(5, base_delay=1.0, max_delay=10.0, jitter=False)
        10.0
    """
    # Calculate exponential delay
    delay = base_delay * (exponential_base ** attempt)

    # Cap at max_delay
    delay = min(delay, max_delay)

    # Add jitter if requested (uniformly distributed between 0 and delay)
    if jitter:
        delay = random.uniform(0, delay)

    return delay


def should_retry(
    exception: Exception,
    retryable_exceptions: Tuple[Type[Exception], ...],
    attempt: int,
    max_attempts: int
) -> bool:
    """
    Determine if an operation should be retried based on exception and attempt count.

    Pure function that encapsulates retry logic without side effects.

    Args:
        exception: The exception that was raised
        retryable_exceptions: Tuple of exception types that should trigger retry
        attempt: Current attempt number (0-indexed)
        max_attempts: Maximum number of attempts allowed

    Returns:
        True if should retry, False otherwise

    Examples:
        >>> should_retry(ValueError(), (ValueError,), attempt=0, max_attempts=3)
        True
        >>> should_retry(ValueError(), (ValueError,), attempt=3, max_attempts=3)
        False
        >>> should_retry(TypeError(), (ValueError,), attempt=0, max_attempts=3)
        False
    """
    # Don't retry if we've exhausted attempts
    if attempt >= max_attempts:
        return False

    # Only retry if exception type matches
    return isinstance(exception, retryable_exceptions)


# ============================================================================
# Synchronous Retry Decorator
# ============================================================================

def retry_sync(
    exceptions: Union[Type[Exception], Tuple[Type[Exception], ...]] = (Exception,),
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    on_retry: Optional[Callable[[Exception, int, float], None]] = None
) -> Callable[[F], F]:
    """
    Decorator for adding retry logic with exponential backoff to synchronous functions.

    Args:
        exceptions: Exception type(s) that should trigger a retry
        max_attempts: Maximum number of attempts (including initial call)
        base_delay: Base delay in seconds for backoff calculation
        max_delay: Maximum delay in seconds
        exponential_base: Base for exponential backoff calculation
        jitter: If True, add random jitter to delays
        on_retry: Optional callback called before each retry: (exception, attempt, delay) -> None

    Returns:
        Decorated function with retry logic

    Example:
        ```python
        @retry_sync(
            exceptions=(requests.RequestException,),
            max_attempts=4,
            base_delay=1.0,
            max_delay=30.0
        )
        def fetch_data(url: str) -> dict:
            response = requests.get(url)
            response.raise_for_status()
            return response.json()
        ```
    """
    # Normalize exceptions to tuple
    if not isinstance(exceptions, tuple):
        exceptions = (exceptions,)

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e

                    # Check if we should retry
                    if not should_retry(e, exceptions, attempt, max_attempts - 1):
                        raise

                    # Calculate delay using pure function
                    delay = calculate_backoff_delay(
                        attempt=attempt,
                        base_delay=base_delay,
                        max_delay=max_delay,
                        exponential_base=exponential_base,
                        jitter=jitter
                    )

                    # Call retry callback if provided
                    if on_retry:
                        on_retry(e, attempt + 1, delay)

                    # Sleep before retry (side effect isolated here)
                    time.sleep(delay)

            # If we get here, all retries failed
            raise last_exception

        return wrapper  # type: ignore

    return decorator


# ============================================================================
# Asynchronous Retry Decorator
# ============================================================================

def retry_async(
    exceptions: Union[Type[Exception], Tuple[Type[Exception], ...]] = (Exception,),
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    on_retry: Optional[Callable[[Exception, int, float], None]] = None
) -> Callable[[F], F]:
    """
    Decorator for adding retry logic with exponential backoff to async functions.

    Args:
        exceptions: Exception type(s) that should trigger a retry
        max_attempts: Maximum number of attempts (including initial call)
        base_delay: Base delay in seconds for backoff calculation
        max_delay: Maximum delay in seconds
        exponential_base: Base for exponential backoff calculation
        jitter: If True, add random jitter to delays
        on_retry: Optional callback called before each retry: (exception, attempt, delay) -> None

    Returns:
        Decorated async function with retry logic

    Example:
        ```python
        @retry_async(
            exceptions=(aiohttp.ClientError,),
            max_attempts=4,
            base_delay=1.0,
            max_delay=30.0
        )
        async def fetch_data(url: str) -> dict:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    response.raise_for_status()
                    return await response.json()
        ```
    """
    # Normalize exceptions to tuple
    if not isinstance(exceptions, tuple):
        exceptions = (exceptions,)

    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e

                    # Check if we should retry
                    if not should_retry(e, exceptions, attempt, max_attempts - 1):
                        raise

                    # Calculate delay using pure function
                    delay = calculate_backoff_delay(
                        attempt=attempt,
                        base_delay=base_delay,
                        max_delay=max_delay,
                        exponential_base=exponential_base,
                        jitter=jitter
                    )

                    # Call retry callback if provided
                    if on_retry:
                        on_retry(e, attempt + 1, delay)

                    # Async sleep before retry (side effect isolated here)
                    await asyncio.sleep(delay)

            # If we get here, all retries failed
            raise last_exception

        return wrapper  # type: ignore

    return decorator


# ============================================================================
# Convenience Functions
# ============================================================================

def create_retry_callback(logger=None) -> Callable[[Exception, int, float], None]:
    """
    Create a retry callback function for logging retry attempts.

    This is a factory function that returns a callback suitable for use
    with the on_retry parameter of retry decorators.

    Args:
        logger: Optional logger instance. If None, prints to stdout.

    Returns:
        Callback function with signature: (exception, attempt, delay) -> None

    Example:
        ```python
        import logging
        logger = logging.getLogger(__name__)

        @retry_sync(
            exceptions=(ValueError,),
            max_attempts=3,
            on_retry=create_retry_callback(logger)
        )
        def flaky_function():
            ...
        ```
    """
    def callback(exception: Exception, attempt: int, delay: float) -> None:
        message = f"Retry attempt {attempt} after {delay:.2f}s due to: {exception}"
        if logger:
            logger.warning(message)
        else:
            print(f"[RETRY] {message}")

    return callback
