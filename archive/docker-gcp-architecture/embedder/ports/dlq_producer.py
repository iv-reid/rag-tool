"""Dead Letter Queue producer port - for failed events."""
from abc import ABC, abstractmethod
from typing import Any


class DLQProducer(ABC):
    """
    Abstract port for publishing failed events to a Dead Letter Queue.

    This interface isolates domain logic from Kafka DLQ implementation.
    Following Dependency Inversion Principle (DIP).
    """

    @abstractmethod
    def send(self, event: dict[str, Any], error: str, retry_count: int) -> None:
        """
        Send failed event to DLQ with error context.

        Args:
            event: Original event data
            error: Error message/reason
            retry_count: Number of retry attempts made

        Raises:
            DLQProducerError: On send failure
        """
        ...

    @abstractmethod
    def close(self) -> None:
        """Close DLQ producer connection cleanly."""
        ...


class DLQProducerError(Exception):
    """Base exception for DLQ producer errors."""

    pass
