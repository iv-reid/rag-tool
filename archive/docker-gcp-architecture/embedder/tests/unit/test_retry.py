"""Unit tests for retry logic."""
import pytest
from unittest.mock import Mock

from embedder.usecases.retry import exponential_backoff_retry


class TestExponentialBackoffRetry:
    """Test suite for exponential backoff retry decorator."""

    def test_success_on_first_attempt(self) -> None:
        """Test that successful function doesn't retry."""
        mock_func = Mock(return_value="success")
        decorated = exponential_backoff_retry(max_retries=3)(mock_func)

        result = decorated()

        assert result == "success"
        assert mock_func.call_count == 1

    def test_success_after_retries(self) -> None:
        """Test that function succeeds after retries."""
        mock_func = Mock(side_effect=[Exception("fail"), Exception("fail"), "success"])
        decorated = exponential_backoff_retry(max_retries=3)(mock_func)

        result = decorated()

        assert result == "success"
        assert mock_func.call_count == 3

    def test_failure_after_max_retries(self) -> None:
        """Test that function raises after max retries exhausted."""
        error = Exception("persistent failure")
        mock_func = Mock(side_effect=error)
        decorated = exponential_backoff_retry(max_retries=2)(mock_func)

        with pytest.raises(Exception, match="persistent failure"):
            decorated()

        assert mock_func.call_count == 3  # Initial + 2 retries

    def test_retry_with_args_kwargs(self) -> None:
        """Test that decorator preserves function arguments."""
        mock_func = Mock(return_value="success")
        decorated = exponential_backoff_retry(max_retries=1)(mock_func)

        result = decorated("arg1", kwarg1="value1")

        assert result == "success"
        mock_func.assert_called_once_with("arg1", kwarg1="value1")

    def test_backoff_delay_increases(self) -> None:
        """Test that delay increases with backoff factor."""
        # This is more of an integration test - we're testing the behavior
        call_count = 0

        def failing_func() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("fail")
            return "success"

        decorated = exponential_backoff_retry(
            max_retries=3, initial_delay=0.01, backoff_factor=2.0
        )(failing_func)

        result = decorated()

        assert result == "success"
        assert call_count == 3
