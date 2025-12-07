import time
from functools import wraps
from typing import Callable, Type, Tuple


def retry_sync(exceptions: Tuple[Type[Exception], ...], tries: int = 3, backoff: float = 2.0):
    """Simple retry decorator for sync functions.

    Args:
        exceptions: tuple of Exception classes to catch and retry on.
        tries: total attempts (including first).
        backoff: multiplicative backoff factor (sleep = backoff ** attempt).
    """
    def decorator(fn: Callable):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            attempt = 0
            while True:
                try:
                    return fn(*args, **kwargs)
                except exceptions as e:
                    attempt += 1
                    if attempt >= tries:
                        raise
                    sleep = backoff ** attempt
                    time.sleep(sleep)
        return wrapper
    return decorator


# For async functions, use tenacity in application code for richer behavior.
