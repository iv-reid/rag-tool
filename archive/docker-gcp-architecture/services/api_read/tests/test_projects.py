"""Tests for project health query endpoints."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from libs.domain.exceptions import AuthorizationError
from services.api_read.routes.projects import get_project_health, list_project_health


class TestGetProjectHealth:
    """Tests for GET /projects/{project_id}/health endpoint."""

    @pytest.mark.asyncio
    async def test_get_project_health_success(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test successful project health retrieval."""
        # Arrange
        project_id = sample_project_health_data["project_id"]
        mock_db_conn.fetchrow_result = sample_project_health_data

        # Act
        response = await get_project_health(
            project_id=project_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert
        assert response.project_id == project_id
        assert response.project_name == "Acme Website Redesign"
        assert response.health_status == "green"
        assert response.health_score == 85
        assert response.tasks_total == 20
        assert response.tasks_completed == 15
        assert response.completion_percentage == 75.0
        assert response.is_on_schedule is True
        assert response.risks == []  # Empty until risks view is implemented

        # Verify authorization
        mock_permission_service.authorize.assert_called_once()
        call_args = mock_permission_service.authorize.call_args
        assert call_args[1]["action"] == "read"
        assert call_args[1]["resource_type"] == "project"
        assert call_args[1]["context"]["project_id"] == project_id

    @pytest.mark.asyncio
    async def test_get_project_health_not_found(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
    ):
        """Test project health query for non-existent project."""
        # Arrange
        project_id = uuid4()
        mock_db_conn.fetchrow_result = None

        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            await get_project_health(
                project_id=project_id,
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service,
            )

        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_get_project_health_authorization_failure(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service_deny,
        sample_project_health_data,
    ):
        """Test authorization failure returns 403."""
        # Arrange
        project_id = sample_project_health_data["project_id"]
        mock_db_conn.fetchrow_result = sample_project_health_data

        # Act & Assert
        with pytest.raises(AuthorizationError):
            await get_project_health(
                project_id=project_id,
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service_deny,
            )

    @pytest.mark.asyncio
    async def test_get_project_health_includes_account_in_context(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test that authorization context includes account_id."""
        # Arrange
        project_id = sample_project_health_data["project_id"]
        account_id = sample_project_health_data["account_id"]
        mock_db_conn.fetchrow_result = sample_project_health_data

        # Act
        await get_project_health(
            project_id=project_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert
        call_args = mock_permission_service.authorize.call_args
        assert call_args[1]["context"]["account_id"] == account_id

    @pytest.mark.asyncio
    async def test_get_project_health_all_metrics_present(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test that all health metrics are returned."""
        # Arrange
        project_id = sample_project_health_data["project_id"]
        mock_db_conn.fetchrow_result = sample_project_health_data

        # Act
        response = await get_project_health(
            project_id=project_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert - task metrics
        assert response.tasks_total == 20
        assert response.tasks_completed == 15
        assert response.tasks_in_progress == 3

        # Assert - schedule metrics
        assert response.days_elapsed == 30
        assert response.days_total == 60
        assert response.schedule_percentage == 50.0

        # Assert - risk metrics
        assert response.high_risks_open == 0
        assert response.total_risks_open == 1
        assert response.risk_score == 10

        # Assert - timeline
        assert response.start_date == "2025-09-20"
        assert response.planned_end_date == "2025-11-20"
        assert response.actual_end_date is None


class TestListProjectHealth:
    """Tests for GET /projects endpoint."""

    @pytest.mark.asyncio
    async def test_list_project_health_success(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test successful project health list retrieval."""
        # Arrange
        mock_db_conn.fetch_results = [sample_project_health_data]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await list_project_health(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        assert len(response) == 1
        assert response[0].project_name == "Acme Website Redesign"
        assert response[0].health_status == "green"

        # Verify authorization
        mock_permission_service.authorize.assert_called_once()

    @pytest.mark.asyncio
    async def test_list_project_health_with_account_filter(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test project health list with account filter."""
        # Arrange
        account_id = uuid4()
        mock_db_conn.fetch_results = [sample_project_health_data]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await list_project_health(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            account_id=account_id,
        )

        # Assert
        assert len(response) == 1

        # Verify query includes account filter
        query = mock_db_conn.fetch_called_with[0][0]
        assert "account_id = $1" in query

    @pytest.mark.asyncio
    async def test_list_project_health_with_status_filter(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test project health list with status filter."""
        # Arrange
        mock_db_conn.fetch_results = [sample_project_health_data]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await list_project_health(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            status="active",
        )

        # Assert
        assert len(response) == 1
        assert response[0].status == "active"

        # Verify query includes status filter
        query = mock_db_conn.fetch_called_with[0][0]
        assert "status = $" in query

    @pytest.mark.asyncio
    async def test_list_project_health_with_health_status_filter(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test project health list with health status filter."""
        # Arrange
        mock_db_conn.fetch_results = [sample_project_health_data]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await list_project_health(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            health_status="green",
        )

        # Assert
        assert len(response) == 1
        assert response[0].health_status == "green"

        # Verify query includes health_status filter
        query = mock_db_conn.fetch_called_with[0][0]
        assert "health_status = $" in query

    @pytest.mark.asyncio
    async def test_list_project_health_client_role_filtered(
        self,
        mock_db_conn,
        mock_actor_client,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test client role only sees their own projects."""
        # Arrange
        mock_db_conn.fetch_results = [sample_project_health_data]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await list_project_health(
            actor=mock_actor_client,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        assert len(response) == 1

        # Verify query includes account filter for client
        query = mock_db_conn.fetch_called_with[0][0]
        assert "account_id = $" in query

    @pytest.mark.asyncio
    async def test_list_project_health_client_without_account_returns_empty(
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
        response = await list_project_health(
            actor=actor,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        assert len(response) == 0

    @pytest.mark.asyncio
    async def test_list_project_health_pagination(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test pagination is applied correctly."""
        # Arrange
        mock_db_conn.fetch_results = [sample_project_health_data]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams(page=2, page_size=25)

        # Act
        response = await list_project_health(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        query = mock_db_conn.fetch_called_with[0][0]
        assert "LIMIT" in query
        assert "OFFSET" in query

    @pytest.mark.asyncio
    async def test_list_project_health_empty_results(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
    ):
        """Test project health list with no results."""
        # Arrange
        mock_db_conn.fetch_results = []

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await list_project_health(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
        )

        # Assert
        assert len(response) == 0

    @pytest.mark.asyncio
    async def test_list_project_health_authorization_failure(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service_deny,
    ):
        """Test authorization failure returns 403."""
        # Arrange
        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act & Assert
        with pytest.raises(AuthorizationError):
            await list_project_health(
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service_deny,
                pagination=pagination,
            )

    @pytest.mark.asyncio
    async def test_list_project_health_multiple_filters(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_project_health_data,
    ):
        """Test combining multiple filters."""
        # Arrange
        account_id = uuid4()
        mock_db_conn.fetch_results = [sample_project_health_data]

        from services.api_read.deps import PaginationParams

        pagination = PaginationParams()

        # Act
        response = await list_project_health(
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            pagination=pagination,
            account_id=account_id,
            status="active",
            health_status="green",
        )

        # Assert
        query = mock_db_conn.fetch_called_with[0][0]
        assert "account_id = $1" in query
        assert "status = $2" in query
        assert "health_status = $3" in query
