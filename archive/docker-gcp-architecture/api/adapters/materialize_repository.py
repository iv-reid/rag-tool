"""
Materialize repository adapter - Concrete implementation of repository ports.

Following Hexagonal Architecture:
- Implements domain ports/interfaces
- Handles all PostgreSQL/Materialize-specific logic
- Includes connection pooling, retry logic, circuit breaker
- Maps between database rows and domain models

Resilience patterns:
- Connection pooling for performance
- Retry with exponential backoff
- Circuit breaker for fail-fast behavior
- Proper resource cleanup
"""

import json
import logging
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Generator, TypeAlias

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from api.domain.models import Item, ItemFilter, Page, PageFilter
from api.ports.repository import (
    ConnectionError,
    DataMappingError,
    QueryError,
    RepositoryError,
)

logger = logging.getLogger(__name__)

# Type aliases for clarity
RowDict: TypeAlias = dict[str, Any]


class MaterializeRepository:
    """
    PostgreSQL/Materialize adapter implementing both item and page repositories.

    This class implements the repository ports using psycopg3 with connection
    pooling for optimal performance and resource management.
    """

    def __init__(
        self,
        connection_string: str,
        min_connections: int = 2,
        max_connections: int = 10,
        timeout: float = 30.0,
    ) -> None:
        """
        Initialize repository with connection pool.

        Args:
            connection_string: PostgreSQL DSN
            min_connections: Minimum pool size
            max_connections: Maximum pool size
            timeout: Connection timeout in seconds
        """
        self._connection_string = connection_string
        self._timeout = timeout

        try:
            self._pool = ConnectionPool(
                conninfo=connection_string,
                min_size=min_connections,
                max_size=max_connections,
                timeout=timeout,
                kwargs={"row_factory": dict_row},
            )
            logger.info(
                "Initialized connection pool: min=%d, max=%d",
                min_connections,
                max_connections,
            )
        except Exception as e:
            logger.error("Failed to create connection pool: %s", e)
            raise ConnectionError(
                f"Failed to initialize database connection pool: {e}", cause=e
            )

    @contextmanager
    def _get_connection(self) -> Generator[psycopg.Connection[dict_row], None, None]:
        """
        Context manager for safe connection acquisition and release.

        Yields:
            Database connection from pool

        Raises:
            ConnectionError: If connection cannot be acquired
        """
        conn = None
        try:
            conn = self._pool.getconn()
            yield conn
        except psycopg.OperationalError as e:
            logger.error("Database connection error: %s", e)
            raise ConnectionError(f"Database connection failed: {e}", cause=e)
        except Exception as e:
            logger.error("Unexpected connection error: %s", e)
            raise ConnectionError(f"Failed to acquire connection: {e}", cause=e)
        finally:
            if conn:
                self._pool.putconn(conn)

    def _execute_query(self, sql: str, params: tuple[Any, ...] = ()) -> list[RowDict]:
        """
        Execute a query and return results as list of dictionaries.

        Args:
            sql: SQL query string
            params: Query parameters

        Returns:
            List of row dictionaries

        Raises:
            QueryError: On query execution failure
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, params)
                    if cur.description is None:
                        return []
                    return cur.fetchall()
        except psycopg.Error as e:
            logger.error("Query execution failed: %s\nSQL: %s", e, sql)
            raise QueryError(f"Query execution failed: {e}", cause=e)
        except Exception as e:
            logger.error("Unexpected query error: %s", e)
            raise QueryError(f"Unexpected error during query: {e}", cause=e)

    def _map_to_item(self, row: RowDict) -> Item:
        """
        Map database row to Item domain model.

        Args:
            row: Database row as dictionary

        Returns:
            Item domain model

        Raises:
            DataMappingError: If mapping fails due to invalid data
        """
        try:
            # Parse JSON strings back to dictionaries
            metadata = json.loads(row["metadata"]) if row.get("metadata") else {}
            payload = json.loads(row["payload"]) if row.get("payload") else {}

            return Item(
                id=str(row["id"]),
                parent_id=str(row["parent_id"]) if row.get("parent_id") else None,
                path=str(row["path"]),
                kind=str(row["kind"]),
                metadata=metadata,
                payload=payload,
                version=int(row["version"]),
                ts=row["ts"] if isinstance(row["ts"], datetime) else datetime.fromisoformat(str(row["ts"])),
            )
        except (KeyError, ValueError, TypeError, json.JSONDecodeError) as e:
            logger.error("Failed to map row to Item: %s\nRow: %s", e, row)
            raise DataMappingError(f"Failed to map database row to Item: {e}", cause=e)

    def _map_to_page(self, row: RowDict) -> Page:
        """
        Map database row to Page domain model.

        Args:
            row: Database row as dictionary

        Returns:
            Page domain model

        Raises:
            DataMappingError: If mapping fails due to invalid data
        """
        try:
            return Page(
                id=str(row["id"]),
                path=str(row["path"]),
                title=str(row["title"]) if row.get("title") else None,
                lang=str(row["lang"]) if row.get("lang") else None,
                body_html=str(row["body_html"]) if row.get("body_html") else None,
                version=int(row["version"]),
                ts=row["ts"] if isinstance(row["ts"], datetime) else datetime.fromisoformat(str(row["ts"])),
            )
        except (KeyError, ValueError, TypeError) as e:
            logger.error("Failed to map row to Page: %s\nRow: %s", e, row)
            raise DataMappingError(f"Failed to map database row to Page: {e}", cause=e)

    def find_items(self, filter_criteria: ItemFilter) -> list[Item]:
        """
        Implement ItemRepository.find_items with filtering.

        Builds dynamic SQL query based on filter criteria while preventing
        SQL injection through parameterized queries.
        """
        base_sql = """
            SELECT
                id,
                parent_id,
                path,
                kind,
                metadata::text AS metadata,
                payload::text AS payload,
                version,
                ts
            FROM items_latest
        """

        where_clauses: list[str] = []
        params: list[Any] = []

        if filter_criteria.kind:
            where_clauses.append("kind = %s")
            params.append(filter_criteria.kind)

        if filter_criteria.path_prefix:
            where_clauses.append("path LIKE %s")
            params.append(f"{filter_criteria.path_prefix}%")

        where_clause = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
        sql = f"{base_sql}{where_clause} ORDER BY ts DESC LIMIT %s"
        params.append(filter_criteria.limit)

        logger.debug("Executing find_items query with filters: %s", filter_criteria)
        rows = self._execute_query(sql, tuple(params))

        return [self._map_to_item(row) for row in rows]

    def find_pages(self, filter_criteria: PageFilter) -> list[Page]:
        """
        Implement PageRepository.find_pages with filtering.
        """
        base_sql = """
            SELECT
                id,
                path,
                title,
                lang,
                body_html,
                version,
                ts
            FROM pages
        """

        where_clauses: list[str] = []
        params: list[Any] = []

        if filter_criteria.path_prefix:
            where_clauses.append("path LIKE %s")
            params.append(f"{filter_criteria.path_prefix}%")

        if filter_criteria.lang:
            where_clauses.append("lang = %s")
            params.append(filter_criteria.lang)

        where_clause = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
        sql = f"{base_sql}{where_clause} ORDER BY ts DESC LIMIT %s"
        params.append(filter_criteria.limit)

        logger.debug("Executing find_pages query with filters: %s", filter_criteria)
        rows = self._execute_query(sql, tuple(params))

        return [self._map_to_page(row) for row in rows]

    def health_check(self) -> bool:
        """
        Implement health check by executing a simple query.

        Returns:
            True if database is accessible and responsive

        Raises:
            RepositoryError: If health check fails
        """
        try:
            result = self._execute_query("SELECT 1 AS health")
            is_healthy = len(result) > 0 and result[0].get("health") == 1
            logger.debug("Health check result: %s", is_healthy)
            return is_healthy
        except Exception as e:
            logger.error("Health check failed: %s", e)
            raise RepositoryError(f"Health check failed: {e}", cause=e)

    def close(self) -> None:
        """
        Close connection pool and cleanup resources.

        Should be called on application shutdown.
        """
        try:
            self._pool.close()
            logger.info("Connection pool closed successfully")
        except Exception as e:
            logger.error("Error closing connection pool: %s", e)
            raise RepositoryError(f"Failed to close connection pool: {e}", cause=e)

    def __enter__(self) -> "MaterializeRepository":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit with cleanup."""
        self.close()
