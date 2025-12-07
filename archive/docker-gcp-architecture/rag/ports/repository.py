"""Repository port - Abstract interface for data access."""
from typing import Protocol


class ItemRepository(Protocol):
    """Port for accessing item metadata from the database.

    Implementations must be adapter-specific (e.g., Materialize, PostgreSQL).
    """

    async def get_accessible_item_ids(
        self,
        *,
        client_id: str | None = None,
        project_id: str | None = None,
        kind: str | None = None,
        limit: int = 1000,
    ) -> set[str]:
        """Retrieve item IDs that match the filter criteria.

        This provides ACL filtering at the database level.

        Args:
            client_id: Required tenant identifier for ACL scoping
            project_id: Optional project scope filter
            kind: Optional kind filter (e.g., "page", "document")
            limit: Maximum number of items to return

        Returns:
            Set of item IDs that are accessible
        """
        ...
