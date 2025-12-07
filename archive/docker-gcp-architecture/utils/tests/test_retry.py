"""
Unit tests for retry utilities.

Tests the pure functions and decorators for exponential backoff retry logic.
"""

import time
import pytest
from unittest.mock import Mock

from utils.retry import (
    calculate_backoff_delay,
    should_retry,
    retry_sync,
    retry_async,
    create_retry_callback
)


class TestCalculateBackoffDelay:
    """Test pure backoff calculation function."""

    def test_exponential_growth_without_jitter(self):
        """Test that delay grows exponentially."""
        delays = [
            calculate_backoff_delay(i, base_delay=1.0, jitter=False)
            for i in range(5)
        ]
        # Should be: 1, 2, 4, 8, 16
        assert delays == [1.0, 2.0, 4.0, 8.0, 16.0]

    def test_respects_max_delay(self):
        """Test that delay is capped at max_delay."""
        delay = calculate_backoff_delay(
            attempt=10,
            base_delay=1.0,
            max_delay=30.0,
            jitter=False
        )
        assert delay == 30.0

    def test_custom_exponential_base(self):
        """Test custom exponential base."""
        delays = [
            calculate_backoff_delay(i, base_delay=1.0, exponential_base=3.0, jitter=False)
            for i in range(3)
        ]
        # Should be: 1, 3, 9
        assert delays == [1.0, 3.0, 9.0]

    def test_jitter_adds_randomness(self):
        """Test that jitter produces different values."""
        delays = [
            calculate_backoff_delay(attempt=2, base_delay=1.0, jitter=True)
            for _ in range(10)
        ]
        # All values should be between 0 and 4
        assert all(0 <= d <= 4.0 for d in delays)
        # Should have some variation (not all the same)
        assert len(set(delays)) > 1

    def test_zero_attempt(self):
        """Test first retry (attempt 0)."""
        delay = calculate_backoff_delay(0, base_delay=2.0, jitter=False)
        assert delay == 2.0


class TestShouldRetry:
    """Test pure retry decision function."""

    def test_retry_on_matching_exception(self):
        """Test that matching exceptions trigger retry."""
        result = should_retry(
            ValueError("test"),
            (ValueError, TypeError),
            attempt=0,
            max_attempts=3
        )
        assert result is True

    def test_no_retry_on_non_matching_exception(self):
        """Test that non-matching exceptions don't trigger retry."""
        result = should_retry(
            RuntimeError("test"),
            (ValueError, TypeError),
            attempt=0,
            max_attempts=3
        )
        assert result is False

    def test_no_retry_when_attempts_exhausted(self):
        """Test that retry stops when max attempts reached."""
        result = should_retry(
            ValueError("test"),
            (ValueError,),
            attempt=3,
            max_attempts=3
        )
        assert result is False

    def test_retry_with_exception_subclass(self):
        """Test that exception subclasses are matched."""
        class CustomError(ValueError):
            pass

        result = should_retry(
            CustomError("test"),
            (ValueError,),
            attempt=0,
            max_attempts=3
        )
        assert result is True


class TestRetrySyncDecorator:
    """Test synchronous retry decorator."""

    def test_successful_call_no_retry(self):
        """Test that successful calls don't retry."""
        mock_func = Mock(return_value="success")

        @retry_sync(max_attempts=3)
        def test_func():
            return mock_func()

        result = test_func()

        assert result == "success"
        assert mock_func.call_count == 1

    def test_retries_on_exception(self):
        """Test that function is retried on exception."""
        mock_func = Mock(side_effect=[ValueError("fail"), ValueError("fail"), "success"])

        @retry_sync(exceptions=(ValueError,), max_attempts=3, base_delay=0.01)
        def test_func():
            return mock_func()

        result = test_func()

        assert result == "success"
        assert mock_func.call_count == 3

    def test_raises_after_max_attempts(self):
        """Test that exception is raised after max attempts."""
        mock_func = Mock(side_effect=ValueError("always fails"))

        @retry_sync(exceptions=(ValueError,), max_attempts=3, base_delay=0.01)
        def test_func():
            return mock_func()

        with pytest.raises(ValueError, match="always fails"):
            test_func()

        assert mock_func.call_count == 3

    def test_does_not_retry_non_matching_exception(self):
        """Test that non-matching exceptions are not retried."""
        mock_func = Mock(side_effect=RuntimeError("not retryable"))

        @retry_sync(exceptions=(ValueError,), max_attempts=3)
        def test_func():
            return mock_func()

        with pytest.raises(RuntimeError, match="not retryable"):
            test_func()

        assert mock_func.call_count == 1

    def test_retry_callback_called(self):
        """Test that retry callback is invoked."""
        callback = Mock()
        mock_func = Mock(side_effect=[ValueError("fail"), "success"])

        @retry_sync(
            exceptions=(ValueError,),
            max_attempts=3,
            base_delay=0.01,
            on_retry=callback
        )
        def test_func():
            return mock_func()

        test_func()

        # Callback should be called once (for the one retry)
        assert callback.call_count == 1
        # Check callback arguments
        exception, attempt, delay = callback.call_args[0]
        assert isinstance(exception, ValueError)
        assert attempt == 1
        assert delay > 0

    def test_preserves_function_metadata(self):
        """Test that decorator preserves function name and docstring."""
        @retry_sync()
        def test_func():
            """Test docstring."""
            pass

        assert test_func.__name__ == "test_func"
        assert test_func.__doc__ == "Test docstring."


class TestRetryAsyncDecorator:
    """Test asynchronous retry decorator."""

    @pytest.mark.asyncio
    async def test_successful_call_no_retry(self):
        """Test that successful async calls don't retry."""
        mock_func = Mock(return_value="success")

        @retry_async(max_attempts=3)
        async def test_func():
            return mock_func()

        result = await test_func()

        assert result == "success"
        assert mock_func.call_count == 1

    @pytest.mark.asyncio
    async def test_retries_on_exception(self):
        """Test that async function is retried on exception."""
        mock_func = Mock(side_effect=[ValueError("fail"), ValueError("fail"), "success"])

        @retry_async(exceptions=(ValueError,), max_attempts=3, base_delay=0.01)
        async def test_func():
            return mock_func()

        result = await test_func()

        assert result == "success"
        assert mock_func.call_count == 3

    @pytest.mark.asyncio
    async def test_raises_after_max_attempts(self):
        """Test that exception is raised after max attempts."""
        mock_func = Mock(side_effect=ValueError("always fails"))

        @retry_async(exceptions=(ValueError,), max_attempts=3, base_delay=0.01)
        async def test_func():
            return mock_func()

        with pytest.raises(ValueError, match="always fails"):
            await test_func()

        assert mock_func.call_count == 3


class TestCreateRetryCallback:
    """Test retry callback factory."""

    def test_creates_callback_without_logger(self):
        """Test callback creation without logger."""
        callback = create_retry_callback()

        # Should be callable
        assert callable(callback)

        # Should not raise when called
        callback(ValueError("test"), attempt=1, delay=1.0)

    def test_creates_callback_with_logger(self):
        """Test callback creation with logger."""
        mock_logger = Mock()
        callback = create_retry_callback(mock_logger)

        callback(ValueError("test error"), attempt=2, delay=1.5)

        # Logger should be called
        mock_logger.warning.assert_called_once()
        call_args = mock_logger.warning.call_args[0][0]
        assert "attempt 2" in call_args.lower()
        assert "test error" in call_args
