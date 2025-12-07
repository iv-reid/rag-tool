"""Tests for pipeline query endpoints."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from libs.domain.exceptions import AuthorizationError
from services.api_read.deps import get_db_connection, get_actor, get_permission_service
from services.api_read.main import app
from services.api_read.routes.pipeline import get_pipeline, get_pipeline_stages


class TestGetPipeline:
    """Tests for GET /pipeline endpoint."""

    @pytest.mark.asyncio
    async def test_get_pipeline_success(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_pipeline_data,
        mock_cache,
    ):
        """Test successful pipeline query returns paginated results."""
        # Arrange
        mock_db_conn.fetchval_result = lambda q, *a: 2 if "COUNT" in q else 62500.0
        mock_db_conn.fetch_results = sample_pipeline_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams(page=1, page_size=50)

        # Act
        response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        # Assert
        assert response.total_count == 2
        assert response.total_pipeline_value == 62500.0
        assert len(response.items) == 2
        assert response.items[0].title == "Website Redesign"
        assert response.items[0].pipeline_value == 37500.0
        assert response.page == 1
        assert response.page_size == 50

        # Verify authorization was called
        mock_permission_service.authorize.assert_called_once()
        call_args = mock_permission_service.authorize.call_args
        assert call_args[1]["action"] == "read"
        assert call_args[1]["resource_type"] == "pipeline"

    @pytest.mark.asyncio
    async def test_get_pipeline_with_account_filter(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_pipeline_data,
        mock_cache,
    ):
        """Test pipeline query with account filter."""
        # Arrange
        account_id = uuid4()
        mock_db_conn.fetchval_result = lambda q, *a: 1 if "COUNT" in q else 37500.0
        mock_db_conn.fetch_results = [sample_pipeline_data[0]]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            account_id=account_id,
            cache=mock_cache,
        )

        # Assert
        assert response.total_count == 1
        assert len(response.items) == 1

        # Verify query includes account filter
        count_query = mock_db_conn.fetchval_called_with[0][0]
        assert "account_id = $1" in count_query

    @pytest.mark.asyncio
    async def test_get_pipeline_with_stage_filter(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_pipeline_data,
        mock_cache,
    ):
        """Test pipeline query with stage filter."""
        # Arrange
        mock_db_conn.fetchval_result = lambda q, *a: 1 if "COUNT" in q else 37500.0
        mock_db_conn.fetch_results = [sample_pipeline_data[0]]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            stage="proposal",
            cache=mock_cache,
        )

        # Assert
        assert len(response.items) == 1
        assert response.items[0].stage == "proposal"

    @pytest.mark.asyncio
    async def test_get_pipeline_with_min_value_filter(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_pipeline_data,
        mock_cache,
    ):
        """Test pipeline query with minimum value filter."""
        # Arrange
        mock_db_conn.fetchval_result = lambda q, *a: 1 if "COUNT" in q else 25000.0
        mock_db_conn.fetch_results = [sample_pipeline_data[1]]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            min_value=75000.0,
            cache=mock_cache,
        )

        # Assert
        assert len(response.items) == 1

        # Verify query includes min_value filter
        count_query = mock_db_conn.fetchval_called_with[0][0]
        assert "estimated_value >=" in count_query

    @pytest.mark.asyncio
    async def test_get_pipeline_client_role_filtered_by_account(
        self,
        mock_db_conn,
        mock_actor_client,
        mock_permission_service,
        sample_pipeline_data,
        mock_cache,
    ):
        """Test client role only sees their own account's pipeline."""
        # Arrange - actor with non-admin role
        mock_db_conn.fetchval_result = lambda q, *a: 1 if "COUNT" in q else 37500.0
        mock_db_conn.fetch_results = [sample_pipeline_data[0]]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_pipeline(
            actor=mock_actor_client,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        # Assert - query should include account filter
        items_query = mock_db_conn.fetch_called_with[0][0]
        assert "account_id = $" in items_query

    @pytest.mark.asyncio
    async def test_get_pipeline_non_admin_without_account_returns_empty(
        self,
        mock_db_conn,
        mock_permission_service,
        mock_cache,
    ):
        """Test non-admin user without account_id gets empty results."""
        # Arrange - actor without account
        from libs.auth.rbac import Actor

        actor = Actor(user_id=uuid4(), role="sales", account_id=None, client_id=None)

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_pipeline(
            actor=actor,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        # Assert
        assert response.total_count == 0
        assert len(response.items) == 0
        assert response.total_pipeline_value == 0.0

    @pytest.mark.asyncio
    async def test_get_pipeline_uses_cache_when_available(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_pipeline_data,
        mock_cache,
    ):
        """Second invocation uses cached response instead of hitting the database."""
        mock_db_conn.fetchval_result = lambda q, *a: 2 if "COUNT" in q else 60000.0
        mock_db_conn.fetch_results = sample_pipeline_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        first_response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        assert first_response.total_count == 2
        assert mock_cache.set_calls == 1

        mock_db_conn.fetch_results = []
        mock_db_conn.fetch_called_with.clear()
        mock_db_conn.fetchval_called_with.clear()

        cached_response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        assert cached_response.total_count == 2
        assert len(mock_db_conn.fetch_called_with) == 0
        assert len(mock_db_conn.fetchval_called_with) == 0
        assert mock_cache.get_calls >= 2

    @pytest.mark.asyncio
    async def test_get_pipeline_authorization_failure(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service_deny,
        mock_cache,
    ):
        """Test authorization failure returns 403."""
        # Arrange
        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act & Assert
        with pytest.raises(AuthorizationError):
            await get_pipeline(
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service_deny,
                pagination=pagination,
                cache=mock_cache,
            )

    @pytest.mark.asyncio
    async def test_get_pipeline_pagination(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_pipeline_data,
        mock_cache,
    ):
        """Test pagination parameters are applied correctly."""
        # Arrange
        mock_db_conn.fetchval_result = lambda q, *a: 100 if "COUNT" in q else 500000.0
        mock_db_conn.fetch_results = sample_pipeline_data

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams(page=2, page_size=10)

        # Act
        response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        # Assert
        assert response.page == 2
        assert response.page_size == 10

        # Verify LIMIT and OFFSET in query
        items_query = mock_db_conn.fetch_called_with[0][0]
        assert "LIMIT" in items_query
        assert "OFFSET" in items_query

    @pytest.mark.asyncio
    async def test_get_pipeline_empty_results(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        mock_cache,
    ):
        """Test pipeline query with no results."""
        # Arrange
        mock_db_conn.fetchval_result = 0
        mock_db_conn.fetch_results = []

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await get_pipeline(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            cache=mock_cache,
        )

        # Assert
        assert response.total_count == 0
        assert len(response.items) == 0
        assert response.total_pipeline_value == 0.0


class TestGetPipelineStages:
    """Tests for GET /pipeline/stages endpoint."""

    @pytest.mark.asyncio
    async def test_get_pipeline_stages_success(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        mock_cache,
    ):
        """Test successful retrieval of pipeline stages."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        mock_db_conn.fetch_results = [
            MockRecord({"stage": "discovery"}),
            MockRecord({"stage": "proposal"}),
            MockRecord({"stage": "negotiation"}),
            MockRecord({"stage": "closed_won"}),
        ]

        # Act
        response = await get_pipeline_stages(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            cache=mock_cache,
        )

        # Assert
        assert len(response) == 4
        assert "discovery" in response
        assert "proposal" in response
        assert "negotiation" in response
        assert "closed_won" in response

        # Verify authorization
        mock_permission_service.authorize.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_pipeline_stages_empty(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        mock_cache,
    ):
        """Test stages endpoint with no data."""
        # Arrange
        mock_db_conn.fetch_results = []

        # Act
        response = await get_pipeline_stages(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            cache=mock_cache,
        )

        # Assert
        assert len(response) == 0

    @pytest.mark.asyncio
    async def test_get_pipeline_stages_authorization_failure(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service_deny,
        mock_cache,
    ):
        """Test authorization failure for stages endpoint."""
        # Act & Assert
        with pytest.raises(AuthorizationError):
            await get_pipeline_stages(
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service_deny,
                cache=mock_cache,
            )
