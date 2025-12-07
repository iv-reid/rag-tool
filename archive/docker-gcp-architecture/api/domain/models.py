"""
Domain models - Pure business entities with no I/O dependencies.

Following Clean Architecture principles:
- No imports of FastAPI, SQLAlchemy, or any I/O libraries
- Immutable dataclasses for value objects
- Type-safe with strict mypy compliance
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class Item:
    """
    Core domain entity representing an item in the lakehouse.

    Business rules:
    - id must be non-empty
    - path must start with '/'
    - version must be positive
    """
    id: str
    parent_id: str | None
    path: str
    kind: str
    metadata: dict[str, Any]
    payload: dict[str, Any]
    version: int
    ts: datetime

    def __post_init__(self) -> None:
        """Validate domain invariants."""
        if not self.id:
            raise ValueError("Item ID cannot be empty")
        if not self.path.startswith('/'):
            raise ValueError("Item path must start with '/'")
        if self.version < 1:
            raise ValueError("Item version must be positive")


@dataclass(frozen=True)
class Page:
    """
    Domain entity representing a page (specialized item projection).

    Business rules:
    - Must have a valid path
    - Language code should follow ISO 639-1 (2-letter) convention
    """
    id: str
    path: str
    title: str | None
    lang: str | None
    body_html: str | None
    version: int
    ts: datetime

    def __post_init__(self) -> None:
        """Validate domain invariants."""
        if not self.path.startswith('/'):
            raise ValueError("Page path must start with '/'")
        if self.lang and len(self.lang) > 10:
            raise ValueError("Language code is too long")


@dataclass(frozen=True)
class ItemFilter:
    """
    Value object for item filtering criteria.
    Encapsulates filtering logic in a type-safe manner.
    """
    kind: str | None = None
    path_prefix: str | None = None
    limit: int = 200

    def __post_init__(self) -> None:
        """Validate filter constraints."""
        if self.limit < 1 or self.limit > 1000:
            raise ValueError("Limit must be between 1 and 1000")


@dataclass(frozen=True)
class PageFilter:
    """
    Value object for page filtering criteria.
    """
    path_prefix: str | None = None
    lang: str | None = None
    limit: int = 200

    def __post_init__(self) -> None:
        """Validate filter constraints."""
        if self.limit < 1 or self.limit > 1000:
            raise ValueError("Limit must be between 1 and 1000")
