"""Event consumer port - abstract interface for message consumption."""
from abc import ABC, abstractmethod
from typing import Iterator

from embedder.domain.models import ItemEvent


class EventConsumer(ABC):
    """
    Abstract port for consuming events from a message broker.

    This interface isolates domain logic from Kafka implementation details.
    Following Dependency Inversion Principle (DIP).
    """

    @abstractmethod
    def consume(self) -> Iterator[ItemEvent]:
        """
        Consume events from the message broker.

        Yields:
            ItemEvent instances

        Raises:
            EventConsumerError: On unrecoverable errors
        """
        ...

    @abstractmethod
    def commit(self) -> None:
        """
        Commit consumer offset.

        Raises:
            EventConsumerError: On commit failure
        """
        ...

    @abstractmethod
    def close(self) -> None:
        """Close consumer connection cleanly."""
        ...


class EventConsumerError(Exception):
    """Base exception for event consumer errors."""

    pass
