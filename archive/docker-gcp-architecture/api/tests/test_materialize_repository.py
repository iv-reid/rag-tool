"""
Unit tests for Materialize repository adapter - CRITICAL SECURITY TESTS.

Tests focus on:
1. SQL injection prevention
2. Connection pool management
3. Data mapping errors
4. Query timeout handling
5. Malformed JSON handling
6. Database connection failures

Following AAA pattern and existing test conventions.
"""

import json
import pytest
from datetime import datetime
from unittest.mock import MagicMock, Mock, patch, call
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from api.adapters.materialize_repository import MaterializeRepository
from api.domain.models import Item, ItemFilter, Page, PageFilter
from api.ports.repository import (
    ConnectionError,
    DataMappingError,
    QueryError,
    RepositoryError,
)


class TestMaterializeRepositoryInitialization:
    """Test repository initialization and connection pool setup."""

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_init_success_creates_connection_pool(self, mock_pool_class):
        """Test successful initialization creates connection pool with correct params."""
        # Arrange
        mock_pool = MagicMock()
        mock_pool_class.return_value = mock_pool
        conn_string = "postgresql://user:pass@localhost:6875/materialize"

        # Act
        repo = MaterializeRepository(
            connection_string=conn_string,
            min_connections=3,
            max_connections=15,
            timeout=45.0,
        )

        # Assert
        mock_pool_class.assert_called_once_with(
            conninfo=conn_string,
            min_size=3,
            max_size=15,
            timeout=45.0,
            kwargs={"row_factory": dict_row},
        )
        assert repo._connection_string == conn_string
        assert repo._timeout == 45.0

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_init_uses_default_pool_sizes(self, mock_pool_class):
        """Test initialization with default pool sizes."""
        # Arrange
        mock_pool_class.return_value = MagicMock()

        # Act
        repo = MaterializeRepository("postgresql://localhost/db")

        # Assert
        call_kwargs = mock_pool_class.call_args[1]
        assert call_kwargs["min_size"] == 2
        assert call_kwargs["max_size"] == 10
        assert call_kwargs["timeout"] == 30.0

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_init_failure_raises_connection_error(self, mock_pool_class):
        """Test initialization failure raises ConnectionError."""
        # Arrange
        mock_pool_class.side_effect = psycopg.OperationalError("Connection refused")

        # Act & Assert
        with pytest.raises(ConnectionError, match="Failed to initialize database connection pool"):
            MaterializeRepository("postgresql://invalid:9999/db")

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_init_failure_preserves_cause(self, mock_pool_class):
        """Test that ConnectionError preserves original exception."""
        # Arrange
        original_error = psycopg.OperationalError("Network unreachable")
        mock_pool_class.side_effect = original_error

        # Act & Assert
        with pytest.raises(ConnectionError) as exc_info:
            MaterializeRepository("postgresql://localhost/db")

        assert exc_info.value.cause == original_error


class TestConnectionManagement:
    """Test connection acquisition, release, and error handling."""

    @pytest.fixture
    def mock_pool(self):
        """Create mock connection pool."""
        pool = MagicMock(spec=ConnectionPool)
        return pool

    @pytest.fixture
    def mock_connection(self):
        """Create mock database connection."""
        conn = MagicMock(spec=psycopg.Connection)
        cursor = MagicMock()
        cursor.description = [("id",), ("path",)]  # Mock column description
        cursor.fetchall.return_value = []
        conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
        conn.cursor.return_value.__exit__ = Mock(return_value=False)
        return conn

    @pytest.fixture
    def repository(self, mock_pool, mock_connection):
        """Create repository with mocked pool."""
        with patch("api.adapters.materialize_repository.ConnectionPool", return_value=mock_pool):
            repo = MaterializeRepository("postgresql://localhost/db")
            mock_pool.getconn.return_value = mock_connection
            return repo

    def test_get_connection_acquires_and_releases(self, repository, mock_pool, mock_connection):
        """Test connection is acquired and properly released."""
        # Act
        with repository._get_connection() as conn:
            assert conn == mock_connection

        # Assert
        mock_pool.getconn.assert_called_once()
        mock_pool.putconn.assert_called_once_with(mock_connection)

    def test_get_connection_releases_on_exception(self, repository, mock_pool, mock_connection):
        """Test connection is released even when exception occurs."""
        # Arrange
        mock_connection.cursor.side_effect = Exception("Query error")

        # Act & Assert
        with pytest.raises(Exception):
            with repository._get_connection() as conn:
                conn.cursor()  # Will raise exception

        # Assert connection was still released
        mock_pool.putconn.assert_called_once_with(mock_connection)

    def test_get_connection_handles_operational_error(self, repository, mock_pool):
        """Test OperationalError is caught and wrapped."""
        # Arrange
        mock_pool.getconn.side_effect = psycopg.OperationalError("Too many connections")

        # Act & Assert
        with pytest.raises(ConnectionError, match="Database connection failed"):
            with repository._get_connection():
                pass

    def test_get_connection_handles_unexpected_error(self, repository, mock_pool):
        """Test unexpected errors are caught and wrapped."""
        # Arrange
        mock_pool.getconn.side_effect = RuntimeError("Unexpected pool error")

        # Act & Assert
        with pytest.raises(ConnectionError, match="Failed to acquire connection"):
            with repository._get_connection():
                pass

    def test_get_connection_no_double_release(self, repository, mock_pool):
        """Test connection not released if acquisition fails."""
        # Arrange
        mock_pool.getconn.side_effect = psycopg.OperationalError("Pool exhausted")

        # Act & Assert
        with pytest.raises(ConnectionError):
            with repository._get_connection():
                pass

        # Assert putconn not called since getconn failed
        mock_pool.putconn.assert_not_called()


class TestSQLInjectionPrevention:
    """CRITICAL: Test SQL injection prevention in all query methods."""

    @pytest.fixture
    def repository(self):
        """Create repository with fully mocked dependencies."""
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            repo = MaterializeRepository("postgresql://localhost/db")
            return repo

    def test_find_items_prevents_sql_injection_in_kind(self, repository):
        """Test kind filter uses parameterized query to prevent SQL injection."""
        # Arrange
        malicious_kind = "'; DROP TABLE items; --"
        filter_criteria = ItemFilter(kind=malicious_kind, limit=10)

        # Mock the _execute_query to capture SQL and params
        repository._execute_query = Mock(return_value=[])

        # Act
        repository.find_items(filter_criteria)

        # Assert - should use parameterized query
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        # Verify SQL uses %s placeholder
        assert "kind = %s" in sql
        assert "DROP TABLE" not in sql

        # Verify malicious input is in params (will be escaped by psycopg)
        assert malicious_kind in params

    def test_find_items_prevents_sql_injection_in_path_prefix(self, repository):
        """Test path_prefix filter prevents SQL injection."""
        # Arrange
        malicious_path = "' OR '1'='1"
        filter_criteria = ItemFilter(path_prefix=malicious_path, limit=10)
        repository._execute_query = Mock(return_value=[])

        # Act
        repository.find_items(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        # Verify parameterized query
        assert "path LIKE %s" in sql
        assert "OR '1'='1" not in sql
        assert f"{malicious_path}%" in params

    def test_find_items_handles_null_byte_injection(self, repository):
        """Test path_prefix handles null byte injection attempts."""
        # Arrange - null bytes can bypass filters in some systems
        malicious_path = "/content\x00/../../etc/passwd"
        filter_criteria = ItemFilter(path_prefix=malicious_path, limit=10)
        repository._execute_query = Mock(return_value=[])

        # Act
        repository.find_items(filter_criteria)

        # Assert - verify null byte is passed as parameter (not in SQL)
        call_args = repository._execute_query.call_args
        params = call_args[0][1]
        assert f"{malicious_path}%" in params

    def test_find_pages_prevents_sql_injection_in_path_prefix(self, repository):
        """Test pages path_prefix filter prevents SQL injection."""
        # Arrange
        malicious_path = "'; DELETE FROM pages; --"
        filter_criteria = PageFilter(path_prefix=malicious_path, limit=10)
        repository._execute_query = Mock(return_value=[])

        # Act
        repository.find_pages(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        assert "path LIKE %s" in sql
        assert "DELETE FROM" not in sql
        assert f"{malicious_path}%" in params

    def test_find_pages_prevents_sql_injection_in_lang(self, repository):
        """Test lang filter prevents SQL injection."""
        # Arrange
        malicious_lang = "en' UNION SELECT * FROM users --"
        filter_criteria = PageFilter(lang=malicious_lang, limit=10)
        repository._execute_query = Mock(return_value=[])

        # Act
        repository.find_pages(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        assert "lang = %s" in sql
        assert "UNION SELECT" not in sql
        assert malicious_lang in params

    @pytest.mark.parametrize("malicious_input", [
        "'; DROP TABLE items; --",
        "' OR '1'='1",
        "admin'--",
        "' UNION SELECT NULL, NULL--",
        "%00",
        "'; UPDATE items SET kind='hacked' WHERE '1'='1",
        "\\'; DELETE FROM items; --",
    ])
    def test_find_items_prevents_various_sql_injections(self, repository, malicious_input):
        """Test various SQL injection patterns are prevented."""
        # Arrange
        filter_criteria = ItemFilter(kind=malicious_input, limit=10)
        repository._execute_query = Mock(return_value=[])

        # Act
        repository.find_items(filter_criteria)

        # Assert - malicious SQL should not appear in query
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]

        # Verify dangerous keywords not in SQL (should be in params)
        dangerous_keywords = ["DROP", "DELETE", "UPDATE", "UNION", "INSERT"]
        for keyword in dangerous_keywords:
            if keyword in malicious_input.upper():
                assert keyword not in sql.replace("SELECT", "").replace("FROM", "")


class TestDataMappingAndValidation:
    """Test data mapping and error handling for invalid data types."""

    @pytest.fixture
    def repository(self):
        """Create repository with mocked dependencies."""
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            repo = MaterializeRepository("postgresql://localhost/db")
            return repo

    def test_map_to_item_success(self, repository):
        """Test successful mapping of valid row to Item."""
        # Arrange
        row = {
            "id": "item-123",
            "parent_id": "parent-456",
            "path": "/content/test",
            "kind": "page",
            "metadata": '{"title": "Test"}',
            "payload": '{"body": "Content"}',
            "version": 5,
            "ts": datetime(2025, 10, 19, 12, 0, 0),
        }

        # Act
        item = repository._map_to_item(row)

        # Assert
        assert item.id == "item-123"
        assert item.parent_id == "parent-456"
        assert item.path == "/content/test"
        assert item.kind == "page"
        assert item.metadata == {"title": "Test"}
        assert item.payload == {"body": "Content"}
        assert item.version == 5
        assert item.ts == datetime(2025, 10, 19, 12, 0, 0)

    def test_map_to_item_handles_null_parent_id(self, repository):
        """Test mapping handles null parent_id."""
        # Arrange
        row = {
            "id": "root-item",
            "parent_id": None,
            "path": "/",
            "kind": "root",
            "metadata": "{}",
            "payload": "{}",
            "version": 1,
            "ts": datetime.now(),
        }

        # Act
        item = repository._map_to_item(row)

        # Assert
        assert item.parent_id is None

    def test_map_to_item_malformed_json_in_metadata_raises_error(self, repository):
        """Test malformed JSON in metadata raises DataMappingError."""
        # Arrange
        row = {
            "id": "item-1",
            "parent_id": None,
            "path": "/test",
            "kind": "page",
            "metadata": "{invalid json}",  # Malformed JSON
            "payload": "{}",
            "version": 1,
            "ts": datetime.now(),
        }

        # Act & Assert
        with pytest.raises(DataMappingError, match="Failed to map database row to Item"):
            repository._map_to_item(row)

    def test_map_to_item_malformed_json_in_payload_raises_error(self, repository):
        """Test malformed JSON in payload raises DataMappingError."""
        # Arrange
        row = {
            "id": "item-1",
            "parent_id": None,
            "path": "/test",
            "kind": "page",
            "metadata": "{}",
            "payload": "{'bad': 'json'}",  # Single quotes - invalid JSON
            "version": 1,
            "ts": datetime.now(),
        }

        # Act & Assert
        with pytest.raises(DataMappingError):
            repository._map_to_item(row)

    def test_map_to_item_invalid_version_type_raises_error(self, repository):
        """Test non-integer version raises DataMappingError."""
        # Arrange
        row = {
            "id": "item-1",
            "parent_id": None,
            "path": "/test",
            "kind": "page",
            "metadata": "{}",
            "payload": "{}",
            "version": "not-a-number",  # Invalid type
            "ts": datetime.now(),
        }

        # Act & Assert
        with pytest.raises(DataMappingError):
            repository._map_to_item(row)

    def test_map_to_item_invalid_timestamp_type_raises_error(self, repository):
        """Test non-datetime timestamp raises DataMappingError."""
        # Arrange
        row = {
            "id": "item-1",
            "parent_id": None,
            "path": "/test",
            "kind": "page",
            "metadata": "{}",
            "payload": "{}",
            "version": 1,
            "ts": "not-a-valid-iso-date",  # Invalid timestamp
        }

        # Act & Assert
        with pytest.raises(DataMappingError):
            repository._map_to_item(row)

    def test_map_to_item_missing_required_field_raises_error(self, repository):
        """Test missing required field raises DataMappingError."""
        # Arrange - missing 'kind' field
        row = {
            "id": "item-1",
            "path": "/test",
            # "kind": "page",  # Missing!
            "metadata": "{}",
            "payload": "{}",
            "version": 1,
            "ts": datetime.now(),
        }

        # Act & Assert
        with pytest.raises(DataMappingError):
            repository._map_to_item(row)

    def test_map_to_item_handles_empty_json_objects(self, repository):
        """Test empty JSON objects in metadata/payload."""
        # Arrange
        row = {
            "id": "item-1",
            "parent_id": None,
            "path": "/test",
            "kind": "page",
            "metadata": None,
            "payload": None,
            "version": 1,
            "ts": datetime.now(),
        }

        # Act
        item = repository._map_to_item(row)

        # Assert
        assert item.metadata == {}
        assert item.payload == {}

    def test_map_to_page_success(self, repository):
        """Test successful mapping of valid row to Page."""
        # Arrange
        row = {
            "id": "page-123",
            "path": "/docs/test",
            "title": "Test Page",
            "lang": "en",
            "body_html": "<h1>Test</h1>",
            "version": 2,
            "ts": datetime(2025, 10, 19, 12, 0, 0),
        }

        # Act
        page = repository._map_to_page(row)

        # Assert
        assert page.id == "page-123"
        assert page.path == "/docs/test"
        assert page.title == "Test Page"
        assert page.lang == "en"
        assert page.body_html == "<h1>Test</h1>"
        assert page.version == 2

    def test_map_to_page_handles_xss_in_body_html(self, repository):
        """Test that body_html with XSS is stored as-is (escaping is frontend concern)."""
        # Arrange
        xss_payload = "<script>alert('xss')</script>"
        row = {
            "id": "page-1",
            "path": "/test",
            "title": "Test",
            "lang": "en",
            "body_html": xss_payload,
            "version": 1,
            "ts": datetime.now(),
        }

        # Act
        page = repository._map_to_page(row)

        # Assert - XSS payload stored as-is (repository doesn't sanitize)
        assert page.body_html == xss_payload

    def test_map_to_page_handles_null_optional_fields(self, repository):
        """Test page mapping with null optional fields."""
        # Arrange
        row = {
            "id": "page-1",
            "path": "/test",
            "title": None,
            "lang": None,
            "body_html": None,
            "version": 1,
            "ts": datetime.now(),
        }

        # Act
        page = repository._map_to_page(row)

        # Assert
        assert page.title is None
        assert page.lang is None
        assert page.body_html is None

    def test_map_to_page_invalid_version_raises_error(self, repository):
        """Test non-integer version raises DataMappingError."""
        # Arrange
        row = {
            "id": "page-1",
            "path": "/test",
            "version": None,  # Invalid
            "ts": datetime.now(),
        }

        # Act & Assert
        with pytest.raises(DataMappingError):
            repository._map_to_page(row)


class TestQueryExecution:
    """Test query execution and error handling."""

    @pytest.fixture
    def repository(self):
        """Create repository with mocked pool."""
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            repo = MaterializeRepository("postgresql://localhost/db")
            return repo

    @pytest.fixture
    def mock_connection_with_cursor(self):
        """Create mock connection with cursor."""
        conn = MagicMock(spec=psycopg.Connection)
        cursor = MagicMock()
        cursor.description = [("id",), ("name",)]
        cursor.fetchall.return_value = [{"id": "1", "name": "test"}]
        conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
        conn.cursor.return_value.__exit__ = Mock(return_value=False)
        return conn, cursor

    def test_execute_query_success(self, repository, mock_connection_with_cursor):
        """Test successful query execution."""
        # Arrange
        conn, cursor = mock_connection_with_cursor
        repository._get_connection = MagicMock()
        repository._get_connection.return_value.__enter__ = Mock(return_value=conn)
        repository._get_connection.return_value.__exit__ = Mock(return_value=False)

        # Act
        result = repository._execute_query("SELECT * FROM items WHERE id = %s", ("123",))

        # Assert
        cursor.execute.assert_called_once_with("SELECT * FROM items WHERE id = %s", ("123",))
        assert len(result) == 1

    def test_execute_query_handles_psycopg_error(self, repository, mock_connection_with_cursor):
        """Test psycopg errors are caught and wrapped."""
        # Arrange
        conn, cursor = mock_connection_with_cursor
        cursor.execute.side_effect = psycopg.DataError("Invalid data type")
        repository._get_connection = MagicMock()
        repository._get_connection.return_value.__enter__ = Mock(return_value=conn)
        repository._get_connection.return_value.__exit__ = Mock(return_value=False)

        # Act & Assert
        with pytest.raises(QueryError, match="Query execution failed"):
            repository._execute_query("SELECT * FROM items")

    def test_execute_query_handles_unexpected_error(self, repository, mock_connection_with_cursor):
        """Test unexpected errors are caught and wrapped."""
        # Arrange
        conn, cursor = mock_connection_with_cursor
        cursor.execute.side_effect = RuntimeError("Unexpected error")
        repository._get_connection = MagicMock()
        repository._get_connection.return_value.__enter__ = Mock(return_value=conn)
        repository._get_connection.return_value.__exit__ = Mock(return_value=False)

        # Act & Assert
        with pytest.raises(QueryError, match="Unexpected error during query"):
            repository._execute_query("SELECT 1")

    def test_execute_query_returns_empty_list_for_non_select(self, repository, mock_connection_with_cursor):
        """Test non-SELECT queries return empty list."""
        # Arrange
        conn, cursor = mock_connection_with_cursor
        cursor.description = None  # No results for INSERT/UPDATE/DELETE
        repository._get_connection = MagicMock()
        repository._get_connection.return_value.__enter__ = Mock(return_value=conn)
        repository._get_connection.return_value.__exit__ = Mock(return_value=False)

        # Act
        result = repository._execute_query("INSERT INTO items VALUES (%s)", ("test",))

        # Assert
        assert result == []


class TestFindItemsIntegration:
    """Test find_items with realistic scenarios."""

    @pytest.fixture
    def repository(self):
        """Create repository with mocked dependencies."""
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            repo = MaterializeRepository("postgresql://localhost/db")
            return repo

    def test_find_items_no_filters_returns_all(self, repository):
        """Test find_items without filters returns all items."""
        # Arrange
        mock_rows = [
            {
                "id": "item-1",
                "parent_id": None,
                "path": "/content/1",
                "kind": "page",
                "metadata": "{}",
                "payload": "{}",
                "version": 1,
                "ts": datetime.now(),
            }
        ]
        repository._execute_query = Mock(return_value=mock_rows)
        filter_criteria = ItemFilter(limit=100)

        # Act
        items = repository.find_items(filter_criteria)

        # Assert
        assert len(items) == 1
        assert items[0].id == "item-1"

    def test_find_items_with_kind_filter(self, repository):
        """Test find_items with kind filter."""
        # Arrange
        repository._execute_query = Mock(return_value=[])
        filter_criteria = ItemFilter(kind="page", limit=50)

        # Act
        repository.find_items(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        assert "WHERE kind = %s" in sql
        assert "page" in params
        assert 50 in params

    def test_find_items_with_path_prefix_filter(self, repository):
        """Test find_items with path prefix filter."""
        # Arrange
        repository._execute_query = Mock(return_value=[])
        filter_criteria = ItemFilter(path_prefix="/content/docs", limit=25)

        # Act
        repository.find_items(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        assert "WHERE path LIKE %s" in sql
        assert "/content/docs%" in params

    def test_find_items_with_multiple_filters(self, repository):
        """Test find_items with multiple filters combined."""
        # Arrange
        repository._execute_query = Mock(return_value=[])
        filter_criteria = ItemFilter(kind="page", path_prefix="/docs", limit=10)

        # Act
        repository.find_items(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        assert "WHERE" in sql
        assert "AND" in sql
        assert "kind = %s" in sql
        assert "path LIKE %s" in sql
        assert "page" in params
        assert "/docs%" in params


class TestFindPagesIntegration:
    """Test find_pages with realistic scenarios."""

    @pytest.fixture
    def repository(self):
        """Create repository with mocked dependencies."""
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            repo = MaterializeRepository("postgresql://localhost/db")
            return repo

    def test_find_pages_no_filters(self, repository):
        """Test find_pages without filters."""
        # Arrange
        mock_rows = [
            {
                "id": "page-1",
                "path": "/docs/intro",
                "title": "Introduction",
                "lang": "en",
                "body_html": "<h1>Intro</h1>",
                "version": 1,
                "ts": datetime.now(),
            }
        ]
        repository._execute_query = Mock(return_value=mock_rows)
        filter_criteria = PageFilter(limit=100)

        # Act
        pages = repository.find_pages(filter_criteria)

        # Assert
        assert len(pages) == 1
        assert pages[0].title == "Introduction"

    def test_find_pages_with_path_prefix_and_lang(self, repository):
        """Test find_pages with both filters."""
        # Arrange
        repository._execute_query = Mock(return_value=[])
        filter_criteria = PageFilter(path_prefix="/docs", lang="en", limit=50)

        # Act
        repository.find_pages(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        assert "WHERE" in sql
        assert "AND" in sql
        assert "path LIKE %s" in sql
        assert "lang = %s" in sql
        assert "/docs%" in params
        assert "en" in params


class TestHealthCheckAndCleanup:
    """Test health check and resource cleanup."""

    @pytest.fixture
    def repository(self):
        """Create repository with mocked dependencies."""
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            repo = MaterializeRepository("postgresql://localhost/db")
            return repo

    def test_health_check_success(self, repository):
        """Test successful health check."""
        # Arrange
        repository._execute_query = Mock(return_value=[{"health": 1}])

        # Act
        result = repository.health_check()

        # Assert
        assert result is True
        repository._execute_query.assert_called_once_with("SELECT 1 AS health")

    def test_health_check_returns_false_on_wrong_value(self, repository):
        """Test health check returns False on unexpected result."""
        # Arrange
        repository._execute_query = Mock(return_value=[{"health": 0}])

        # Act
        result = repository.health_check()

        # Assert
        assert result is False

    def test_health_check_returns_false_on_empty_result(self, repository):
        """Test health check returns False on empty result."""
        # Arrange
        repository._execute_query = Mock(return_value=[])

        # Act
        result = repository.health_check()

        # Assert
        assert result is False

    def test_health_check_raises_on_query_error(self, repository):
        """Test health check raises RepositoryError on query failure."""
        # Arrange
        repository._execute_query = Mock(side_effect=QueryError("Connection lost"))

        # Act & Assert
        with pytest.raises(RepositoryError, match="Health check failed"):
            repository.health_check()

    def test_close_closes_pool(self, repository):
        """Test close() closes connection pool."""
        # Arrange
        repository._pool.close = Mock()

        # Act
        repository.close()

        # Assert
        repository._pool.close.assert_called_once()

    def test_close_handles_errors(self, repository):
        """Test close() raises RepositoryError on failure."""
        # Arrange
        repository._pool.close.side_effect = Exception("Close failed")

        # Act & Assert
        with pytest.raises(RepositoryError, match="Failed to close connection pool"):
            repository.close()

    def test_context_manager_enter(self, repository):
        """Test context manager __enter__ returns self."""
        # Act
        result = repository.__enter__()

        # Assert
        assert result is repository

    def test_context_manager_exit_calls_close(self, repository):
        """Test context manager __exit__ calls close()."""
        # Arrange
        repository.close = Mock()

        # Act
        repository.__exit__(None, None, None)

        # Assert
        repository.close.assert_called_once()

    def test_context_manager_usage(self):
        """Test repository can be used as context manager."""
        # Arrange
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            # Act
            with MaterializeRepository("postgresql://localhost/db") as repo:
                # Assert
                assert repo is not None
                repo._pool.close = Mock()

            # Assert close was called
            repo._pool.close.assert_called()


class TestBoundaryConditions:
    """Test edge cases and boundary conditions."""

    @pytest.fixture
    def repository(self):
        """Create repository with mocked dependencies."""
        with patch("api.adapters.materialize_repository.ConnectionPool"):
            repo = MaterializeRepository("postgresql://localhost/db")
            return repo

    def test_find_items_with_limit_1(self, repository):
        """Test minimum valid limit."""
        # Arrange
        repository._execute_query = Mock(return_value=[])
        filter_criteria = ItemFilter(limit=1)

        # Act
        repository.find_items(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        params = call_args[0][1]
        assert 1 in params

    def test_find_items_with_limit_1000(self, repository):
        """Test maximum valid limit."""
        # Arrange
        repository._execute_query = Mock(return_value=[])
        filter_criteria = ItemFilter(limit=1000)

        # Act
        repository.find_items(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        params = call_args[0][1]
        assert 1000 in params

    def test_find_items_empty_path_prefix(self, repository):
        """Test empty string path prefix."""
        # Arrange
        repository._execute_query = Mock(return_value=[])
        filter_criteria = ItemFilter(path_prefix="", limit=10)

        # Act
        repository.find_items(filter_criteria)

        # Assert
        call_args = repository._execute_query.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        # Empty string should still add WHERE clause
        assert "WHERE" in sql
        assert "%" in params

    def test_map_to_item_with_very_large_json(self, repository):
        """Test mapping with large JSON payloads."""
        # Arrange
        large_dict = {f"key_{i}": f"value_{i}" for i in range(1000)}
        row = {
            "id": "item-1",
            "parent_id": None,
            "path": "/test",
            "kind": "page",
            "metadata": json.dumps(large_dict),
            "payload": json.dumps(large_dict),
            "version": 1,
            "ts": datetime.now(),
        }

        # Act
        item = repository._map_to_item(row)

        # Assert
        assert len(item.metadata) == 1000
        assert len(item.payload) == 1000
