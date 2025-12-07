"""
Utility functions and helpers for E2E tests.

Provides:
- Test data generators
- Assertion helpers
- Retry mechanisms
- Logging utilities
- Performance measurement tools
"""

import asyncio
import functools
import logging
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, TypeVar
from uuid import uuid4

logger = logging.getLogger(__name__)

T = TypeVar('T')


# ============================================================================
# Retry Utilities
# ============================================================================

async def wait_for_condition(
    condition_func: Callable[[], bool],
    timeout: float = 30.0,
    interval: float = 0.5,
    error_message: str = "Condition not met within timeout"
) -> None:
    """
    Wait for a condition to become true.

    Args:
        condition_func: Function that returns True when condition is met
        timeout: Maximum time to wait in seconds
        interval: Time between checks in seconds
        error_message: Error message if timeout occurs

    Raises:
        TimeoutError: If condition not met within timeout
    """
    start_time = time.time()
    end_time = start_time + timeout

    while time.time() < end_time:
        if condition_func():
            return

        await asyncio.sleep(interval)

    raise TimeoutError(error_message)


async def retry_async(
    func: Callable[..., Any],
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,)
) -> Any:
    """
    Retry an async function with exponential backoff.

    Args:
        func: Async function to retry
        max_attempts: Maximum number of attempts
        delay: Initial delay between attempts in seconds
        backoff: Multiplier for delay after each attempt
        exceptions: Tuple of exceptions to catch

    Returns:
        Result of successful function call

    Raises:
        Last exception if all attempts fail
    """
    current_delay = delay
    last_exception = None

    for attempt in range(max_attempts):
        try:
            return await func()
        except exceptions as e:
            last_exception = e
            if attempt < max_attempts - 1:
                logger.warning(
                    f"Attempt {attempt + 1}/{max_attempts} failed: {e}. "
                    f"Retrying in {current_delay}s..."
                )
                await asyncio.sleep(current_delay)
                current_delay *= backoff
            else:
                logger.error(f"All {max_attempts} attempts failed")

    raise last_exception


# ============================================================================
# Test Data Generators
# ============================================================================

def generate_test_item(
    item_id: str | None = None,
    kind: str = "page",
    **overrides: Any
) -> Dict[str, Any]:
    """
    Generate a test item with realistic data.

    Args:
        item_id: Optional item ID (generated if not provided)
        kind: Type of item (page, file, etc.)
        **overrides: Override default values

    Returns:
        Dictionary representing a test item
    """
    item_id = item_id or f"item_{uuid4().hex}"

    default_item = {
        "id": item_id,
        "parent_id": None,
        "path": f"/test/{kind}/{item_id}",
        "kind": kind,
        "metadata": {
            "created_by": "test_user",
            "test": True,
        },
        "payload": {
            "title": f"Test {kind.title()} {item_id[:8]}",
            "body_html": f"<p>Test content for {item_id}</p>",
        },
        "version": 1,
        "ts": datetime.now(timezone.utc),
    }

    # Apply overrides
    default_item.update(overrides)

    return default_item


def generate_test_event(
    event_type: str = "ItemCreated",
    item_id: str | None = None,
    **overrides: Any
) -> Dict[str, Any]:
    """
    Generate a test Kafka event.

    Args:
        event_type: Type of event (ItemCreated, ItemUpdated, etc.)
        item_id: Optional item ID
        **overrides: Override default values

    Returns:
        Dictionary representing a Kafka event
    """
    item_id = item_id or f"item_{uuid4().hex}"

    default_event = {
        "event_type": event_type,
        "id": item_id,
        "parent_id": None,
        "path": f"/test/{item_id}",
        "kind": "page",
        "metadata": {},
        "data": {
            "title": f"Test Item {item_id[:8]}",
            "body_html": "<p>Test content</p>",
        },
        "version": 1,
        "ts": datetime.now(timezone.utc).isoformat(),
    }

    # Apply overrides
    default_event.update(overrides)

    return default_event


def generate_test_documents(count: int, kind: str = "page") -> List[Dict[str, Any]]:
    """
    Generate multiple test documents.

    Args:
        count: Number of documents to generate
        kind: Type of documents

    Returns:
        List of test document dictionaries
    """
    return [
        generate_test_item(kind=kind, item_id=f"bulk_{kind}_{i}")
        for i in range(count)
    ]


# ============================================================================
# Assertion Helpers
# ============================================================================

def assert_event_structure(event: Dict[str, Any], event_type: str | None = None) -> None:
    """
    Assert that an event has the correct structure.

    Args:
        event: Event dictionary to validate
        event_type: Expected event type (optional)

    Raises:
        AssertionError: If event structure is invalid
    """
    required_fields = ["event_type", "id", "path", "kind", "version", "ts"]

    for field in required_fields:
        assert field in event, f"Event missing required field: {field}"

    if event_type:
        assert event["event_type"] == event_type, \
            f"Expected event_type={event_type}, got {event['event_type']}"


def assert_item_structure(item: Dict[str, Any]) -> None:
    """
    Assert that an item has the correct structure.

    Args:
        item: Item dictionary to validate

    Raises:
        AssertionError: If item structure is invalid
    """
    required_fields = ["id", "path", "kind", "version"]

    for field in required_fields:
        assert field in item, f"Item missing required field: {field}"

    assert item["path"].startswith("/"), "Path must start with /"
    assert item["version"] >= 1, "Version must be >= 1"


def assert_vector_payload(payload: Dict[str, Any], item_id: str) -> None:
    """
    Assert that a Qdrant vector payload has the correct structure.

    Args:
        payload: Vector payload to validate
        item_id: Expected item ID

    Raises:
        AssertionError: If payload structure is invalid
    """
    assert "item_id" in payload, "Payload missing item_id"
    assert payload["item_id"] == item_id, f"Expected item_id={item_id}"
    assert "text" in payload, "Payload missing text"
    assert "chunk_id" in payload or "path" in payload, \
        "Payload missing chunk_id or path"


# ============================================================================
# Performance Measurement
# ============================================================================

@contextmanager
def measure_time(operation_name: str):
    """
    Context manager to measure operation execution time.

    Args:
        operation_name: Name of the operation being measured

    Yields:
        Dictionary to store timing information

    Example:
        with measure_time("database_query") as timing:
            # Perform operation
            pass
        print(f"Duration: {timing['duration']:.3f}s")
    """
    timing_info = {"name": operation_name, "start": time.perf_counter()}

    try:
        yield timing_info
    finally:
        timing_info["end"] = time.perf_counter()
        timing_info["duration"] = timing_info["end"] - timing_info["start"]

        logger.info(
            f"Operation '{operation_name}' took {timing_info['duration']:.3f}s"
        )


class PerformanceMonitor:
    """
    Monitor performance metrics across multiple operations.

    Usage:
        monitor = PerformanceMonitor()

        with monitor.track("operation1"):
            # Perform operation
            pass

        with monitor.track("operation2"):
            # Perform operation
            pass

        print(monitor.summary())
    """

    def __init__(self):
        self.metrics: List[Dict[str, Any]] = []

    @contextmanager
    def track(self, operation_name: str):
        """Track an operation."""
        start_time = time.perf_counter()

        try:
            yield
        finally:
            duration = time.perf_counter() - start_time
            self.metrics.append({
                "operation": operation_name,
                "duration": duration,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

    def summary(self) -> Dict[str, Any]:
        """Get performance summary."""
        if not self.metrics:
            return {"total_operations": 0, "total_duration": 0}

        durations = [m["duration"] for m in self.metrics]

        return {
            "total_operations": len(self.metrics),
            "total_duration": sum(durations),
            "avg_duration": sum(durations) / len(durations),
            "min_duration": min(durations),
            "max_duration": max(durations),
            "operations": self.metrics,
        }

    def clear(self):
        """Clear all metrics."""
        self.metrics.clear()


# ============================================================================
# Logging Utilities
# ============================================================================

def setup_test_logging(level: str = "INFO") -> None:
    """
    Setup logging for E2E tests.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR)
    """
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler()]
    )


@contextmanager
def log_test_section(section_name: str):
    """
    Context manager to log test sections.

    Args:
        section_name: Name of the test section

    Example:
        with log_test_section("Database Setup"):
            # Setup code
            pass
    """
    logger.info(f"=== {section_name} - START ===")
    start_time = time.perf_counter()

    try:
        yield
    finally:
        duration = time.perf_counter() - start_time
        logger.info(f"=== {section_name} - COMPLETE ({duration:.3f}s) ===")


# ============================================================================
# Data Validation
# ============================================================================

def validate_kafka_event(event: Dict[str, Any]) -> bool:
    """
    Validate Kafka event structure and content.

    Args:
        event: Event to validate

    Returns:
        True if valid, False otherwise
    """
    try:
        assert_event_structure(event)

        # Additional validations
        assert isinstance(event["version"], int)
        assert event["version"] >= 1

        assert isinstance(event["path"], str)
        assert event["path"].startswith("/")

        return True

    except AssertionError as e:
        logger.error(f"Event validation failed: {e}")
        return False


def validate_qdrant_point(point: Any) -> bool:
    """
    Validate Qdrant point structure.

    Args:
        point: Qdrant point to validate

    Returns:
        True if valid, False otherwise
    """
    try:
        assert hasattr(point, "id"), "Point missing id"
        assert hasattr(point, "vector"), "Point missing vector"
        assert hasattr(point, "payload"), "Point missing payload"

        assert isinstance(point.vector, (list, tuple))
        assert len(point.vector) > 0

        assert isinstance(point.payload, dict)

        return True

    except AssertionError as e:
        logger.error(f"Qdrant point validation failed: {e}")
        return False


# ============================================================================
# Test Helpers
# ============================================================================

async def wait_for_kafka_message(
    consumer: Any,
    predicate: Callable[[Dict], bool],
    timeout: float = 10.0
) -> Dict[str, Any] | None:
    """
    Wait for a Kafka message matching a predicate.

    Args:
        consumer: Kafka consumer
        predicate: Function to test messages
        timeout: Maximum time to wait

    Returns:
        Matching message or None if timeout
    """
    end_time = time.time() + timeout

    while time.time() < end_time:
        messages = consumer.poll(timeout_ms=1000)

        for topic_partition, records in messages.items():
            for record in records:
                if predicate(record.value):
                    return record.value

    return None


async def wait_for_qdrant_points(
    client: Any,
    collection_name: str,
    filter_condition: Any,
    expected_count: int = 1,
    timeout: float = 30.0
) -> List[Any]:
    """
    Wait for Qdrant points matching a filter.

    Args:
        client: Qdrant client
        collection_name: Collection to search
        filter_condition: Qdrant filter
        expected_count: Number of points to wait for
        timeout: Maximum time to wait

    Returns:
        List of matching points

    Raises:
        TimeoutError: If expected points not found
    """
    end_time = time.time() + timeout

    while time.time() < end_time:
        results = client.scroll(
            collection_name=collection_name,
            scroll_filter=filter_condition,
            limit=expected_count * 2,
        )

        if len(results[0]) >= expected_count:
            return results[0]

        await asyncio.sleep(0.5)

    raise TimeoutError(
        f"Expected {expected_count} points, found {len(results[0])}"
    )


# ============================================================================
# Cleanup Utilities
# ============================================================================

class TestCleanupManager:
    """
    Manage test cleanup actions.

    Ensures cleanup happens even if test fails.

    Usage:
        cleanup = TestCleanupManager()
        cleanup.add(lambda: delete_test_data())

        try:
            # Test code
            pass
        finally:
            cleanup.run_all()
    """

    def __init__(self):
        self.cleanup_actions: List[Callable] = []

    def add(self, cleanup_func: Callable):
        """Add a cleanup action."""
        self.cleanup_actions.append(cleanup_func)

    async def run_all(self):
        """Run all cleanup actions."""
        for action in reversed(self.cleanup_actions):
            try:
                if asyncio.iscoroutinefunction(action):
                    await action()
                else:
                    action()
            except Exception as e:
                logger.error(f"Cleanup action failed: {e}")

    def clear(self):
        """Clear all cleanup actions."""
        self.cleanup_actions.clear()
