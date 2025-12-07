"""
Repository ports - Abstract interfaces defining data access contracts.

Following the Dependency Inversion Principle (SOLID):
- High-level business logic depends on these abstractions
- Low-level adapters implement these protocols
- Domain layer remains independent of infrastructure

Following Interface Segregation Principle (SOLID):
- Separate interfaces for different query responsibilities
- Clients depend only on methods they use
"""

from abc import ABC, abstractmethod
from typing import Protocol

from api.domain.models import Item, ItemFilter, Page, PageFilter


class ItemRepository(Protocol):
    """
    Port for item data access.

    This is a Protocol (structural typing) rather than ABC to allow
    for more flexible implementations and easier testing with duck typing.
    """

    def find_items(self, filter_criteria: ItemFilter) -> list[Item]:
        """
        Retrieve items matching the given filter criteria.

        Args:
            filter_criteria: Filtering and pagination parameters

        Returns:
            List of items ordered by timestamp descending

        Raises:
            RepositoryError: On infrastructure failures
        """
        ...

    def health_check(self) -> bool:
        """
        Verify repository connectivity and health.

        Returns:
            True if repository is healthy and accessible

        Raises:
            RepositoryError: On connectivity failures
        """
        ...


class PageRepository(Protocol):
    """
    Port for page data access.

    Separated from ItemRepository following ISP - clients that only
    need pages don't need to depend on the full item interface.
    """

    def find_pages(self, filter_criteria: PageFilter) -> list[Page]:
        """
        Retrieve pages matching the given filter criteria.

        Args:
            filter_criteria: Filtering and pagination parameters

        Returns:
            List of pages ordered by timestamp descending

        Raises:
            RepositoryError: On infrastructure failures
        """
        ...


class RepositoryError(Exception):
    """
    Base exception for repository operations.

    Encapsulates infrastructure errors and translates them to
    domain-level exceptions, maintaining architectural boundaries.
    """

    def __init__(self, message: str, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.cause = cause


class ConnectionError(RepositoryError):
    """Raised when database connection fails."""
    pass


class QueryError(RepositoryError):
    """Raised when query execution fails."""
    pass


class DataMappingError(RepositoryError):
    """Raised when data cannot be mapped to domain models."""
    pass
