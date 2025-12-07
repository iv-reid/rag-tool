"""Tests for finance and AR aging query endpoints."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from libs.domain.exceptions import AuthorizationError
from services.api_read.routes.finance import get_ar_aging


class TestGetARaging:
    """Tests for GET /finance/ar-aging endpoint."""

    @pytest.mark.asyncio
    async def test_get_ar_aging_success(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
        sample_ar_aging_data,
        mock_cache,
    ):
        """Test successful AR aging report retrieval."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 30000.0,
            }
        )

        mock_db_conn.fetchval_result = 1  # Total count
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = sample_ar_aging_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        # Assert
        assert response.total_count == 1
        assert len(response.accounts) == 1
        assert response.accounts[0].account_name == "Acme Corp"
        assert response.accounts[0].total_due == 30000.0
        assert response.accounts[0].overdue_amount == 5000.0

        # Verify aging buckets
        assert response.summary.days_0_30 == 25000.0
        assert response.summary.days_31_60 == 5000.0
        assert response.summary.days_61_90 == 0.0
        assert response.summary.days_over_90 == 0.0
        assert response.summary.total_due == 30000.0

        # Verify authorization
        mock_permission_service.authorize.assert_called_once()
        call_args = mock_permission_service.authorize.call_args
        assert call_args[1]["action"] == "read"
        assert call_args[1]["resource_type"] == "ar_aging"

    @pytest.mark.asyncio
    async def test_get_ar_aging_with_account_filter(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
        sample_ar_aging_data,
        mock_cache,
    ):
        """Test AR aging with account filter."""
        # Arrange
        account_id = uuid4()
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 30000.0,
            }
        )

        mock_db_conn.fetchval_result = 1
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = [sample_ar_aging_data[0]]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            account_id=account_id,
            cache=mock_cache,
        )

        # Assert
        assert len(response.accounts) == 1

        # Verify query includes account filter
        count_query = mock_db_conn.fetchval_called_with[0][0]
        assert "account_id = $1" in count_query

    @pytest.mark.asyncio
    async def test_get_ar_aging_with_min_overdue_filter(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
        sample_ar_aging_data,
        mock_cache,
    ):
        """Test AR aging with minimum overdue filter."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 30000.0,
            }
        )

        mock_db_conn.fetchval_result = 1
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = sample_ar_aging_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            min_overdue=1000.0,
            cache=mock_cache,
        )

        # Assert
        assert len(response.accounts) == 1

        # Verify query includes min_overdue filter
        count_query = mock_db_conn.fetchval_called_with[0][0]
        assert "overdue_amount >=" in count_query

    @pytest.mark.asyncio
    async def test_get_ar_aging_client_role_filtered(
        self,
        mock_db_conn,
        mock_actor_client,
        mock_permission_service,
        sample_ar_aging_data,
        mock_cache,
    ):
        """Test client role only sees their own account."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 30000.0,
            }
        )

        mock_db_conn.fetchval_result = 1
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = sample_ar_aging_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=mock_actor_client,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        # Assert
        assert len(response.accounts) == 1

        # Verify query includes account filter for client
        accounts_query = mock_db_conn.fetch_called_with[0][0]
        assert "account_id = $" in accounts_query

    @pytest.mark.asyncio
    async def test_get_ar_aging_uses_cache_on_subsequent_calls(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
        sample_ar_aging_data,
        mock_cache,
    ):
        """Cached response should prevent duplicate database queries."""
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 5000.0,
                "days_31_60": 1000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 6000.0,
            }
        )

        mock_db_conn.fetchval_result = 1
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = sample_ar_aging_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        first = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        assert first.total_count == 1
        assert mock_cache.set_calls == 1

        mock_db_conn.fetch_results = []
        mock_db_conn.fetchrow_result = None
        mock_db_conn.fetch_called_with.clear()
        mock_db_conn.fetchval_called_with.clear()

        cached = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        assert cached.total_count == 1
        assert len(mock_db_conn.fetch_called_with) == 0
        assert len(mock_db_conn.fetchval_called_with) == 0
        assert mock_cache.get_calls >= 2

    @pytest.mark.asyncio
    async def test_get_ar_aging_client_without_account_returns_empty(
        self,
        mock_db_conn,
        mock_permission_service,
    ):
        """Test client without account_id gets empty results."""
        # Arrange - client without account
        from libs.auth.rbac import Actor

        actor = Actor(user_id=uuid4(), role="client", account_id=None, client_id=None)

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=actor,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        assert response.total_count == 0
        assert len(response.accounts) == 0
        assert response.summary.total_due == 0.0

    @pytest.mark.asyncio
    async def test_get_ar_aging_authorization_failure(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service_deny,
    ):
        """Test authorization failure returns 403."""
        # Arrange
        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act & Assert
        with pytest.raises(AuthorizationError):
            await get_ar_aging(
                actor=mock_actor_finance,
                conn=mock_db_conn,
                permissions=mock_permission_service_deny,
                pagination=pagination,
            )

    @pytest.mark.asyncio
    async def test_get_ar_aging_aging_buckets_structure(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
        sample_ar_aging_data,
    ):
        """Test AR aging buckets are properly structured."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 30000.0,
            }
        )

        mock_db_conn.fetchval_result = 1
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = sample_ar_aging_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert - account aging buckets
        account = response.accounts[0]
        assert account.aging.days_0_30 == 25000.0
        assert account.aging.days_31_60 == 5000.0
        assert account.aging.days_61_90 == 0.0
        assert account.aging.days_over_90 == 0.0
        assert account.aging.total_due == 30000.0

    @pytest.mark.asyncio
    async def test_get_ar_aging_pagination(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
        sample_ar_aging_data,
    ):
        """Test pagination is applied correctly."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 30000.0,
            }
        )

        mock_db_conn.fetchval_result = 100
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = sample_ar_aging_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams(page=3, page_size=20)

        # Act
        response = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        assert response.page == 3
        assert response.page_size == 20

        # Verify LIMIT and OFFSET in query
        accounts_query = mock_db_conn.fetch_called_with[0][0]
        assert "LIMIT" in accounts_query
        assert "OFFSET" in accounts_query

    @pytest.mark.asyncio
    async def test_get_ar_aging_empty_results(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
    ):
        """Test AR aging with no results."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 0.0,
                "days_31_60": 0.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 0.0,
            }
        )

        mock_db_conn.fetchval_result = 0
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = []

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        assert response.total_count == 0
        assert len(response.accounts) == 0
        assert response.summary.total_due == 0.0

    @pytest.mark.asyncio
    async def test_get_ar_aging_sorted_by_overdue(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
    ):
        """Test AR aging results are sorted by overdue amount."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 50000.0,
                "days_31_60": 10000.0,
                "days_61_90": 5000.0,
                "days_over_90": 2000.0,
                "total_due": 67000.0,
            }
        )

        mock_db_conn.fetchval_result = 2
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = []

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert - verify ORDER BY clause
        accounts_query = mock_db_conn.fetch_called_with[0][0]
        assert "ORDER BY overdue_amount DESC" in accounts_query

    @pytest.mark.asyncio
    async def test_get_ar_aging_invoice_counts(
        self,
        mock_db_conn,
        mock_actor_finance,
        mock_permission_service,
        sample_ar_aging_data,
    ):
        """Test invoice counts are included in response."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        summary_row = MockRecord(
            {
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
                "total_due": 30000.0,
            }
        )

        mock_db_conn.fetchval_result = 1
        mock_db_conn.fetchrow_result = summary_row
        mock_db_conn.fetch_results = sample_ar_aging_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_ar_aging(
            actor=mock_actor_finance,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        account = response.accounts[0]
        assert account.invoice_count == 5
        assert account.unpaid_invoice_count == 2
        assert account.oldest_invoice_days == 45
