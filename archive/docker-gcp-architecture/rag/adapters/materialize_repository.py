"""Materialize repository adapter - Concrete implementation for PostgreSQL wire protocol."""
import asyncio
from typing import Any

import psycopg

from rag.domain.errors import RetrievalError


class MaterializeRepository:
    """Repository adapter for Materialize via psycopg (async).

    This adapter implements the ItemRepository port using Materialize's
    PostgreSQL wire protocol.
    """

    def __init__(self, connection_string: str) -> None:
        """Initialize repository with connection string.

        Args:
            connection_string: PostgreSQL connection string
        """
        self._dsn = connection_string

    async def get_accessible_item_ids(
        self,
        *,
        client_id: str | None = None,
        project_id: str | None = None,
        kind: str | None = None,
        limit: int = 1000,
    ) -> set[str]:
        """Retrieve accessible item IDs from Materialize.

        Args:
            kind: Optional kind filter
            limit: Maximum items to retrieve

        Returns:
            Set of accessible item IDs

        Raises:
            RetrievalError: If database query fails
        """
        try:
            # Run sync psycopg in thread pool to avoid blocking
            return await asyncio.to_thread(
                self._query_items,
                client_id,
                project_id,
                kind,
                limit,
            )
        except Exception as e:
            raise RetrievalError(f"Failed to retrieve item IDs: {e}") from e

    def _query_items(
        self,
        client_id: str | None,
        project_id: str | None,
        kind: str | None,
        limit: int,
    ) -> set[str]:
        """Synchronous query execution (run in thread pool).

        Args:
            kind: Optional kind filter
            limit: Maximum items

        Returns:
            Set of item IDs
        """
        if not client_id or not client_id.strip():
            raise RetrievalError("client_id is required for access-controlled queries")

        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                query = [
                    "SELECT id FROM items_latest WHERE client_id = %s",
                ]
                params: list[Any] = [client_id]

                if project_id:
                    query.append("AND project_id = %s")
                    params.append(project_id)

                if kind:
                    query.append("AND kind = %s")
                    params.append(kind)

                query.append("ORDER BY ts DESC LIMIT %s")
                params.append(limit)

                cur.execute(" ".join(query), tuple(params))
                return {row[0] for row in cur.fetchall()}
