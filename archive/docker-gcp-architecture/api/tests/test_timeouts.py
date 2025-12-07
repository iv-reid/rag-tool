"""
Timeout tests for API layer - Database query timeouts and connection pool exhaustion.

CRITICAL TESTS for:
1. Database query timeouts
2. Connection pool exhaustion
3. Health check timeouts
4. Slow query detection
5. Connection acquisition timeouts

These tests verify the system fails gracefully under timeout conditions
rather than hanging indefinitely.
"""

import pytest
import time
from unittest.mock import Mock, MagicMock, patch
import psycopg

from api.adapters.materialize_repository import MaterializeRepository
from api.ports.repository import ConnectionError, QueryError


class TestDatabaseQueryTimeouts:
    """Test database query timeout handling."""

    @pytest.fixture
    def mock_slow_connection(self):
        """Create mock connection that simulates slow queries."""
        conn = MagicMock()
        cursor = MagicMock()

        def slow_execute(*args, **kwargs):
            """Simulate slow query that exceeds timeout."""
            time.sleep(0.1)  # Simulate slow query
            raise psycopg.OperationalError("query timeout")

        cursor.execute.side_effect = slow_execute
        cursor.description = [("id",)]
        conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
        conn.cursor.return_value.__exit__ = Mock(return_value=False)
        return conn

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_query_timeout_raises_query_error(self, mock_pool_class, mock_slow_connection):
        """Test query timeout raises QueryError."""
        # Arrange
        mock_pool = MagicMock()
        mock_pool.getconn.return_value = mock_slow_connection
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", timeout=0.05)

        # Act & Assert
        with pytest.raises(QueryError, match="Query execution failed"):
            repo._execute_query("SELECT * FROM items WHERE id = %s", ("slow-query",))

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_connection_acquisition_timeout(self, mock_pool_class):
        """Test connection pool timeout when all connections busy."""
        # Arrange
        mock_pool = MagicMock()
        mock_pool.getconn.side_effect = psycopg.OperationalError("connection pool timeout")
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", timeout=1.0)

        # Act & Assert
        with pytest.raises(ConnectionError, match="Database connection failed"):
            with repo._get_connection():
                pass

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_health_check_timeout_raises_repository_error(self, mock_pool_class):
        """Test health check timeout is handled properly."""
        # Arrange
        mock_pool = MagicMock()
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", timeout=0.1)
        repo._execute_query = Mock(side_effect=psycopg.OperationalError("timeout"))

        # Act & Assert
        with pytest.raises(Exception):  # health_check wraps in RepositoryError
            repo.health_check()

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_find_items_timeout_propagates_error(self, mock_pool_class, mock_slow_connection):
        """Test find_items timeout propagates QueryError."""
        # Arrange
        mock_pool = MagicMock()
        mock_pool.getconn.return_value = mock_slow_connection
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", timeout=0.05)

        from api.domain.models import ItemFilter
        filter_criteria = ItemFilter(kind="page", limit=100)

        # Act & Assert
        with pytest.raises(QueryError):
            repo.find_items(filter_criteria)

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_find_pages_timeout_propagates_error(self, mock_pool_class, mock_slow_connection):
        """Test find_pages timeout propagates QueryError."""
        # Arrange
        mock_pool = MagicMock()
        mock_pool.getconn.return_value = mock_slow_connection
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", timeout=0.05)

        from api.domain.models import PageFilter
        filter_criteria = PageFilter(path_prefix="/docs", limit=50)

        # Act & Assert
        with pytest.raises(QueryError):
            repo.find_pages(filter_criteria)


class TestConnectionPoolExhaustion:
    """Test connection pool exhaustion scenarios."""

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_pool_exhaustion_raises_connection_error(self, mock_pool_class):
        """Test connection pool exhaustion raises ConnectionError."""
        # Arrange
        mock_pool = MagicMock()
        mock_pool.getconn.side_effect = psycopg.PoolTimeout("connection pool exhausted")
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository(
            "postgresql://localhost/db",
            min_connections=2,
            max_connections=5,
            timeout=1.0
        )

        # Act & Assert
        with pytest.raises(ConnectionError, match="Failed to acquire connection"):
            with repo._get_connection():
                pass

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_multiple_concurrent_queries_respect_pool_limit(self, mock_pool_class):
        """Test multiple concurrent queries don't exceed pool limit."""
        # Arrange
        mock_pool = MagicMock()
        connection_count = 0

        def getconn_counter():
            nonlocal connection_count
            connection_count += 1
            if connection_count > 10:  # Simulate max pool size
                raise psycopg.PoolTimeout("pool exhausted")
            conn = MagicMock()
            cursor = MagicMock()
            cursor.description = [("id",)]
            cursor.fetchall.return_value = []
            conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
            conn.cursor.return_value.__exit__ = Mock(return_value=False)
            return conn

        mock_pool.getconn.side_effect = getconn_counter
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", max_connections=10)

        # Act - try to acquire 15 connections (should fail after 10)
        acquired = 0
        with pytest.raises(ConnectionError):
            for i in range(15):
                with repo._get_connection():
                    acquired += 1

        # Assert - should have failed before acquiring all 15
        assert acquired <= 10


class TestTimeoutConfiguration:
    """Test timeout configuration and validation."""

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_custom_timeout_passed_to_pool(self, mock_pool_class):
        """Test custom timeout is passed to connection pool."""
        # Arrange & Act
        repo = MaterializeRepository(
            "postgresql://localhost/db",
            timeout=45.0
        )

        # Assert
        call_kwargs = mock_pool_class.call_args[1]
        assert call_kwargs["timeout"] == 45.0

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_default_timeout_is_30_seconds(self, mock_pool_class):
        """Test default timeout is 30 seconds."""
        # Arrange & Act
        repo = MaterializeRepository("postgresql://localhost/db")

        # Assert
        call_kwargs = mock_pool_class.call_args[1]
        assert call_kwargs["timeout"] == 30.0

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_zero_timeout_passed_correctly(self, mock_pool_class):
        """Test zero timeout (no timeout) can be configured."""
        # Arrange & Act
        repo = MaterializeRepository("postgresql://localhost/db", timeout=0.0)

        # Assert
        call_kwargs = mock_pool_class.call_args[1]
        assert call_kwargs["timeout"] == 0.0


class TestSlowQueryScenarios:
    """Test slow query detection and handling."""

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_slow_query_completes_within_timeout(self, mock_pool_class):
        """Test slow but acceptable query completes successfully."""
        # Arrange
        conn = MagicMock()
        cursor = MagicMock()

        def slow_but_ok_execute(*args, **kwargs):
            """Simulate query that's slow but within timeout."""
            time.sleep(0.01)  # 10ms delay
            cursor.description = [("id",)]
            cursor.fetchall.return_value = [{"id": "1"}]

        cursor.execute.side_effect = slow_but_ok_execute
        cursor.description = [("id",)]
        cursor.fetchall.return_value = [{"id": "1"}]
        conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
        conn.cursor.return_value.__exit__ = Mock(return_value=False)

        mock_pool = MagicMock()
        mock_pool.getconn.return_value = conn
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", timeout=1.0)

        # Act
        result = repo._execute_query("SELECT * FROM items LIMIT 10")

        # Assert - should complete successfully
        assert len(result) == 1

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_extremely_slow_query_raises_error(self, mock_pool_class):
        """Test extremely slow query raises timeout error."""
        # Arrange
        conn = MagicMock()
        cursor = MagicMock()

        def very_slow_execute(*args, **kwargs):
            """Simulate query that exceeds any reasonable timeout."""
            raise psycopg.errors.QueryCanceled("canceling statement due to statement timeout")

        cursor.execute.side_effect = very_slow_execute
        conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
        conn.cursor.return_value.__exit__ = Mock(return_value=False)

        mock_pool = MagicMock()
        mock_pool.getconn.return_value = conn
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db", timeout=0.1)

        # Act & Assert
        with pytest.raises(QueryError, match="Query execution failed"):
            repo._execute_query("SELECT * FROM massive_table WHERE complex_condition")


class TestConnectionLeakPrevention:
    """Test that connections are always released, even on timeout."""

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_connection_released_on_query_timeout(self, mock_pool_class):
        """Test connection is returned to pool even when query times out."""
        # Arrange
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = psycopg.OperationalError("timeout")
        conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
        conn.cursor.return_value.__exit__ = Mock(return_value=False)

        mock_pool = MagicMock()
        mock_pool.getconn.return_value = conn
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db")

        # Act
        with pytest.raises(QueryError):
            repo._execute_query("SELECT * FROM items")

        # Assert - connection should be released (putconn called)
        mock_pool.putconn.assert_called_once_with(conn)

    @patch("api.adapters.materialize_repository.ConnectionPool")
    def test_connection_released_on_unexpected_error(self, mock_pool_class):
        """Test connection released even on unexpected errors."""
        # Arrange
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = RuntimeError("unexpected error")
        conn.cursor.return_value.__enter__ = Mock(return_value=cursor)
        conn.cursor.return_value.__exit__ = Mock(return_value=False)

        mock_pool = MagicMock()
        mock_pool.getconn.return_value = conn
        mock_pool_class.return_value = mock_pool

        repo = MaterializeRepository("postgresql://localhost/db")

        # Act
        with pytest.raises(QueryError):
            repo._execute_query("SELECT 1")

        # Assert
        mock_pool.putconn.assert_called_once_with(conn)
