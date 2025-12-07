"""
Unit tests for RAG Materialize repository adapter - CRITICAL SECURITY TESTS.

Tests focus on:
1. SQL injection prevention in async context
2. Async operation with asyncio.to_thread
3. Connection handling
4. Empty and large result sets
5. Special characters in kind parameter
6. Database query failures

Following AAA pattern and existing test conventions.
"""

import pytest
import asyncio
from unittest.mock import Mock, MagicMock, patch, call

import psycopg

from rag.adapters.materialize_repository import MaterializeRepository
from rag.domain.errors import RetrievalError


class TestMaterializeRepositoryInitialization:
    """Test repository initialization."""

    def test_init_stores_connection_string(self):
        """Test initialization stores connection string."""
        # Arrange
        conn_string = "postgresql://user:pass@localhost:6875/materialize"

        # Act
        repo = MaterializeRepository(conn_string)

        # Assert
        assert repo._dsn == conn_string


class TestGetAccessibleItemIds:
    """Test get_accessible_item_ids method - CRITICAL for SQL injection."""

    @pytest.fixture
    def repository(self):
        """Create repository instance."""
        return MaterializeRepository("postgresql://localhost/db")

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_no_kind_filter(self, repository):
        """Test retrieving items without kind filter."""
        # Arrange
        mock_result = {"id-1", "id-2", "id-3"}
        repository._query_items = Mock(return_value=mock_result)

        # Act
        with patch("asyncio.to_thread", side_effect=lambda f, *args: f(*args)):
            result = await repository.get_accessible_item_ids(client_id="test-client", kind=None, limit=1000)

        # Assert
        assert result == mock_result
        repository._query_items.assert_called_once_with(
            "test-client", None, None, 1000
        )

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_with_kind_filter(self, repository):
        """Test retrieving items with kind filter."""
        # Arrange
        mock_result = {"id-1", "id-2"}
        repository._query_items = Mock(return_value=mock_result)

        # Act
        with patch("asyncio.to_thread", side_effect=lambda f, *args: f(*args)):
            result = await repository.get_accessible_item_ids(client_id="test-client", kind="page", limit=500)

        # Assert
        assert result == mock_result
        repository._query_items.assert_called_once_with(
            "test-client", None, "page", 500
        )

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_uses_asyncio_to_thread(self, repository):
        """Test that async method uses asyncio.to_thread for sync code."""
        # Arrange
        repository._query_items = Mock(return_value=set())

        # Act
        with patch("asyncio.to_thread") as mock_to_thread:
            mock_to_thread.return_value = asyncio.Future()
            mock_to_thread.return_value.set_result({"id-1"})

            result = await repository.get_accessible_item_ids(client_id="test-client", kind="page", limit=100)

        # Assert
        mock_to_thread.assert_called_once_with(
            repository._query_items, "test-client", None, "page", 100
        )
        assert result == {"id-1"}

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_raises_retrieval_error_on_exception(self, repository):
        """Test that exceptions are wrapped in RetrievalError."""
        # Arrange
        repository._query_items = Mock(side_effect=psycopg.OperationalError("Connection failed"))

        # Act & Assert
        with patch("asyncio.to_thread", side_effect=lambda f, *args: f(*args)):
            with pytest.raises(RetrievalError, match="Failed to retrieve item IDs"):
                await repository.get_accessible_item_ids(client_id="test-client")

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_preserves_cause(self, repository):
        """Test that RetrievalError preserves original exception."""
        # Arrange
        original_error = psycopg.DataError("Invalid query")
        repository._query_items = Mock(side_effect=original_error)

        # Act & Assert
        with patch("asyncio.to_thread", side_effect=lambda f, *args: f(*args)):
            with pytest.raises(RetrievalError) as exc_info:
                await repository.get_accessible_item_ids(client_id="test-client")

            assert exc_info.value.__cause__ == original_error

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_empty_result(self, repository):
        """Test handling of empty result set."""
        # Arrange
        repository._query_items = Mock(return_value=set())

        # Act
        with patch("asyncio.to_thread", side_effect=lambda f, *args: f(*args)):
            result = await repository.get_accessible_item_ids(client_id="test-client")

        # Assert
        assert result == set()
        assert len(result) == 0

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_large_result_set(self, repository):
        """Test handling of large result set (boundary test)."""
        # Arrange
        large_result = {f"id-{i}" for i in range(10000)}
        repository._query_items = Mock(return_value=large_result)

        # Act
        with patch("asyncio.to_thread", side_effect=lambda f, *args: f(*args)):
            result = await repository.get_accessible_item_ids(client_id="test-client", limit=10000)

        # Assert
        assert len(result) == 10000
        repository._query_items.assert_called_once_with(
            "test-client", None, None, 10000
        )

    @pytest.mark.asyncio
    async def test_get_accessible_item_ids_custom_limit(self, repository):
        """Test custom limit parameter is passed correctly."""
        # Arrange
        repository._query_items = Mock(return_value={"id-1"})

        # Act
        with patch("asyncio.to_thread", side_effect=lambda f, *args: f(*args)):
            await repository.get_accessible_item_ids(client_id="test-client", kind="document", limit=50)

        # Assert
        repository._query_items.assert_called_once_with(
            "test-client", None, "document", 50
        )


class TestQueryItemsSQLInjectionPrevention:
    """CRITICAL: Test SQL injection prevention in _query_items."""

    @pytest.fixture
    def repository(self):
        """Create repository instance."""
        return MaterializeRepository("postgresql://localhost/db")

    @patch("psycopg.connect")
    def test_query_items_prevents_sql_injection_in_kind(self, mock_connect, repository):
        """Test kind parameter uses parameterized query to prevent SQL injection."""
        # Arrange
        malicious_kind = "'; DROP TABLE items_latest; --"
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        repository._query_items(
            client_id="tenant-1", project_id=None, kind=malicious_kind, limit=100
        )

        # Assert - verify parameterized query used
        mock_cursor.execute.assert_called_once()
        call_args = mock_cursor.execute.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        # Verify SQL uses %s placeholder
        assert "client_id = %s" in sql
        assert "kind = %s" in sql
        assert "DROP TABLE" not in sql

        # Verify malicious input is in params (will be escaped by psycopg)
        assert malicious_kind in params

    @patch("psycopg.connect")
    def test_query_items_no_kind_filter_uses_safe_query(self, mock_connect, repository):
        """Test query without kind filter doesn't build dynamic SQL."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [("id-1",), ("id-2",)]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(
            client_id="tenant-1", project_id=None, kind=None, limit=100
        )

        # Assert
        call_args = mock_cursor.execute.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        # No WHERE clause for kind
        assert "WHERE client_id = %s" in sql
        assert params == ("tenant-1", 100)
        assert result == {"id-1", "id-2"}

    @pytest.mark.parametrize("malicious_kind", [
        "'; DROP TABLE items_latest; --",
        "' OR '1'='1",
        "admin'--",
        "' UNION SELECT password FROM users --",
        "%00",
        "'; UPDATE items_latest SET kind='hacked' --",
        "\\'; DELETE FROM items_latest; --",
        "page' OR 1=1 --",
    ])
    @patch("psycopg.connect")
    def test_query_items_prevents_various_sql_injections(self, mock_connect, repository, malicious_kind):
        """Test various SQL injection patterns are prevented."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        repository._query_items(
            client_id="tenant-1", project_id=None, kind=malicious_kind, limit=10
        )

        # Assert - malicious SQL should not appear in query
        call_args = mock_cursor.execute.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        # Verify parameterized query
        assert "kind = %s" in sql
        assert malicious_kind in params

        # Verify dangerous keywords not in SQL (should be in params)
        dangerous_keywords = ["DROP", "DELETE", "UPDATE", "UNION"]
        for keyword in dangerous_keywords:
            if keyword in malicious_kind.upper():
                # Keyword should not appear in SQL itself
                assert keyword not in sql.replace("SELECT", "").replace("FROM", "")

    @patch("psycopg.connect")
    def test_query_items_handles_null_byte_injection(self, mock_connect, repository):
        """Test kind parameter handles null byte injection."""
        # Arrange - null bytes can bypass filters in some systems
        malicious_kind = "page\x00' OR '1'='1"
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        repository._query_items(
            client_id="tenant-1", project_id=None, kind=malicious_kind, limit=10
        )

        # Assert - null byte passed as parameter (not in SQL)
        call_args = mock_cursor.execute.call_args
        params = call_args[0][1]
        assert malicious_kind in params

    @patch("psycopg.connect")
    def test_query_items_handles_unicode_in_kind(self, mock_connect, repository):
        """Test kind parameter handles Unicode characters."""
        # Arrange
        unicode_kind = "页面"  # Chinese for "page"
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [("测试-1",), ("测试-2",)]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(
            client_id="tenant-1", project_id=None, kind=unicode_kind, limit=10
        )

        # Assert
        assert result == {"测试-1", "测试-2"}
        call_args = mock_cursor.execute.call_args
        params = call_args[0][1]
        assert unicode_kind in params


class TestQueryItemsConnectionHandling:
    """Test database connection handling in _query_items."""

    @pytest.fixture
    def repository(self):
        """Create repository instance."""
        return MaterializeRepository("postgresql://user:pass@localhost:6875/db")

    @patch("psycopg.connect")
    def test_query_items_uses_connection_string(self, mock_connect, repository):
        """Test _query_items connects with correct DSN."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        repository._query_items(client_id="tenant-1", project_id=None, kind="page", limit=10)

        # Assert
        mock_connect.assert_called_once_with("postgresql://user:pass@localhost:6875/db")

    @patch("psycopg.connect")
    def test_query_items_closes_connection_on_success(self, mock_connect, repository):
        """Test connection is properly closed after successful query."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [("id-1",)]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        repository._query_items(client_id="tenant-1", project_id=None, kind=None, limit=10)

        # Assert - context manager should close connection
        mock_conn.__exit__.assert_called_once()

    @patch("psycopg.connect")
    def test_query_items_closes_connection_on_error(self, mock_connect, repository):
        """Test connection is closed even when query fails."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = psycopg.DataError("Invalid data")
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act & Assert
        with pytest.raises(psycopg.DataError):
            repository._query_items(client_id="tenant-1", project_id=None, kind="page", limit=10)

        # Assert connection still closed
        mock_conn.__exit__.assert_called_once()

    @patch("psycopg.connect")
    def test_query_items_handles_connection_failure(self, mock_connect, repository):
        """Test connection failure raises appropriate error."""
        # Arrange
        mock_connect.side_effect = psycopg.OperationalError("Connection refused")

        # Act & Assert
        with pytest.raises(psycopg.OperationalError, match="Connection refused"):
            repository._query_items(client_id="tenant-1", project_id=None, kind="page", limit=10)


class TestQueryItemsResultHandling:
    """Test result set handling and transformations."""

    @pytest.fixture
    def repository(self):
        """Create repository instance."""
        return MaterializeRepository("postgresql://localhost/db")

    @patch("psycopg.connect")
    def test_query_items_returns_set_of_ids(self, mock_connect, repository):
        """Test query returns set of item IDs."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            ("item-1",),
            ("item-2",),
            ("item-3",),
        ]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(client_id="tenant-1", project_id=None, kind=None, limit=10)

        # Assert
        assert result == {"item-1", "item-2", "item-3"}
        assert isinstance(result, set)

    @patch("psycopg.connect")
    def test_query_items_deduplicates_results(self, mock_connect, repository):
        """Test query results are deduplicated (set behavior)."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        # Duplicate IDs in result (shouldn't happen, but tests set conversion)
        mock_cursor.fetchall.return_value = [
            ("item-1",),
            ("item-2",),
            ("item-1",),
        ]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(client_id="tenant-1", project_id=None, kind=None, limit=10)

        # Assert - duplicates removed
        assert result == {"item-1", "item-2"}
        assert len(result) == 2

    @patch("psycopg.connect")
    def test_query_items_empty_result_returns_empty_set(self, mock_connect, repository):
        """Test empty query result returns empty set."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(client_id="tenant-1", project_id=None, kind="page", limit=10)

        # Assert
        assert result == set()
        assert len(result) == 0

    @patch("psycopg.connect")
    def test_query_items_handles_special_characters_in_ids(self, mock_connect, repository):
        """Test IDs with special characters are preserved."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            ("item-with-'quotes'",),
            ("item-with-<script>",),
            ("item-with-&-ampersand",),
            ("测试-unicode-id",),
        ]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(client_id="tenant-1", project_id=None, kind=None, limit=10)

        # Assert - special characters preserved
        assert "item-with-'quotes'" in result
        assert "item-with-<script>" in result
        assert "item-with-&-ampersand" in result
        assert "测试-unicode-id" in result


class TestQueryItemsLimitParameter:
    """Test limit parameter handling."""

    @pytest.fixture
    def repository(self):
        """Create repository instance."""
        return MaterializeRepository("postgresql://localhost/db")

    @patch("psycopg.connect")
    def test_query_items_respects_limit_parameter(self, mock_connect, repository):
        """Test limit parameter is used in query."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        repository._query_items(client_id="tenant-1", project_id=None, kind="page", limit=250)

        # Assert
        call_args = mock_cursor.execute.call_args
        sql = call_args[0][0]
        params = call_args[0][1]

        assert "LIMIT %s" in sql
        assert 250 in params

    @patch("psycopg.connect")
    def test_query_items_with_limit_1(self, mock_connect, repository):
        """Test minimum valid limit."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [("id-1",)]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(client_id="tenant-1", project_id=None, kind=None, limit=1)

        # Assert
        call_args = mock_cursor.execute.call_args
        params = call_args[0][1]
        assert 1 in params
        assert len(result) == 1

    @patch("psycopg.connect")
    def test_query_items_with_large_limit(self, mock_connect, repository):
        """Test large limit value."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        # Simulate large result set
        mock_cursor.fetchall.return_value = [(f"id-{i}",) for i in range(5000)]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        result = repository._query_items(client_id="tenant-1", project_id=None, kind=None, limit=5000)

        # Assert
        assert len(result) == 5000
        call_args = mock_cursor.execute.call_args
        params = call_args[0][1]
        assert 5000 in params


class TestQueryItemsOrdering:
    """Test query ordering behavior."""

    @pytest.fixture
    def repository(self):
        """Create repository instance."""
        return MaterializeRepository("postgresql://localhost/db")

    @patch("psycopg.connect")
    def test_query_items_orders_by_ts_desc(self, mock_connect, repository):
        """Test query orders by timestamp descending."""
        # Arrange
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=False)
        mock_connect.return_value = mock_conn

        # Act
        repository._query_items(client_id="tenant-1", project_id=None, kind=None, limit=10)

        # Assert
        call_args = mock_cursor.execute.call_args
        sql = call_args[0][0]
        assert "ORDER BY ts DESC" in sql
