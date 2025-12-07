"""Tests for client portal query endpoints."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from libs.domain.exceptions import AuthorizationError
from services.api_read.routes.clients import get_client_portal, get_client_projects


class TestGetClientPortal:
    """Tests for GET /clients/{client_id}/portal endpoint."""

    @pytest.mark.asyncio
    async def test_get_client_portal_success(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
        mock_cache,
    ):
        """Test successful client portal retrieval."""
        # Arrange
        client_id = sample_client_portal_data["account"]["account_id"]

        # Set up mock responses
        mock_db_conn.fetchrow_result = lambda q, *a: (
            sample_client_portal_data["account"]
            if "account_id" in q and "LIMIT 1" in q
            else sample_client_portal_data["finance"]
        )
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        response = await get_client_portal(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            cache=mock_cache,
        )

        # Assert
        assert response.account_id == client_id
        assert response.account_name == "Acme Corp"
        assert response.client_name == "Acme Corporation"
        assert len(response.projects) == 1
        assert response.projects[0].project_name == "Website Redesign"
        assert response.projects_active == 1
        assert response.projects_completed == 0
        assert response.total_invoiced == 100000.0
        assert response.total_paid == 70000.0
        assert response.total_due == 30000.0

        # Verify authorization
        mock_permission_service.authorize.assert_called_once()
        call_args = mock_permission_service.authorize.call_args
        assert call_args[1]["action"] == "read"
        assert call_args[1]["resource_type"] == "client_portal"
        assert call_args[1]["context"]["client_id"] == client_id

    @pytest.mark.asyncio
    async def test_get_client_portal_not_found(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        mock_cache,
    ):
        """Test client portal query for non-existent client."""
        # Arrange
        client_id = uuid4()
        mock_db_conn.fetchrow_result = None

        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            await get_client_portal(
                client_id=client_id,
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service,
                cache=mock_cache,
            )

        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_get_client_portal_authorization_failure(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service_deny,
        mock_cache,
    ):
        """Test authorization failure returns 403."""
        # Arrange
        client_id = uuid4()

        # Act & Assert
        with pytest.raises(AuthorizationError):
            await get_client_portal(
                client_id=client_id,
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service_deny,
                cache=mock_cache,
            )

    @pytest.mark.asyncio
    async def test_get_client_portal_client_can_only_see_own(
        self,
        mock_db_conn,
        mock_permission_service,
        sample_client_portal_data,
        mock_cache,
    ):
        """Test client user can only access their own portal."""
        # Arrange - client trying to access their own account
        from libs.auth.rbac import Actor

        client_id = sample_client_portal_data["account"]["account_id"]
        actor = Actor(
            user_id=uuid4(),
            role="client",
            account_id=client_id,
            client_id=str(client_id),
        )

        mock_db_conn.fetchrow_result = lambda q, *a: (
            sample_client_portal_data["account"]
            if "account_id" in q and "LIMIT 1" in q
            else sample_client_portal_data["finance"]
        )
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        response = await get_client_portal(
            client_id=client_id,
            actor=actor,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            cache=mock_cache,
        )

        # Assert - should succeed
        assert response.account_id == client_id

    @pytest.mark.asyncio
    async def test_get_client_portal_client_cannot_see_other_account(
        self,
        mock_db_conn,
        mock_permission_service,
        sample_client_portal_data,
        mock_cache,
    ):
        """Test client user cannot access another account's portal."""
        # Arrange - client trying to access different account
        from libs.auth.rbac import Actor

        client_id = sample_client_portal_data["account"]["account_id"]
        different_account_id = uuid4()

        actor = Actor(
            user_id=uuid4(),
            role="client",
            account_id=different_account_id,
            client_id=str(different_account_id),
        )

        mock_db_conn.fetchrow_result = sample_client_portal_data["account"]

        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            await get_client_portal(
                client_id=client_id,
                actor=actor,
                conn=mock_db_conn,
                permissions=mock_permission_service,
                cache=mock_cache,
            )

        assert exc_info.value.status_code == 403
        assert "access denied" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_get_client_portal_project_counts(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        mock_cache,
    ):
        """Test project counts are calculated correctly."""
        # Arrange
        from services.api_read.tests.conftest import MockRecord

        client_id = uuid4()
        account_data = MockRecord(
            {
                "account_id": client_id,
                "account_name": "Test Corp",
                "client_name": "Test Corporation",
            }
        )

        projects_data = [
            MockRecord(
                {
                    "project_id": uuid4(),
                    "project_name": "Project 1",
                    "status": "active",
                    "health_status": "green",
                    "completion_percentage": 50.0,
                    "start_date": "2025-09-01",
                    "planned_end_date": "2025-11-01",
                    "last_update_at": "2025-10-20T15:30:00",
                    "deliverables_total": 10,
                    "deliverables_approved": 5,
                    "invoices_total": 2,
                    "invoices_paid": 1,
                }
            ),
            MockRecord(
                {
                    "project_id": uuid4(),
                    "project_name": "Project 2",
                    "status": "completed",
                    "health_status": "green",
                    "completion_percentage": 100.0,
                    "start_date": "2025-07-01",
                    "planned_end_date": "2025-09-01",
                    "last_update_at": "2025-09-01T12:00:00",
                    "deliverables_total": 8,
                    "deliverables_approved": 8,
                    "invoices_total": 3,
                    "invoices_paid": 3,
                }
            ),
            MockRecord(
                {
                    "project_id": uuid4(),
                    "project_name": "Project 3",
                    "status": "active",
                    "health_status": "yellow",
                    "completion_percentage": 75.0,
                    "start_date": "2025-08-15",
                    "planned_end_date": "2025-10-30",
                    "last_update_at": "2025-10-19T10:00:00",
                    "deliverables_total": 5,
                    "deliverables_approved": 3,
                    "invoices_total": 1,
                    "invoices_paid": 0,
                }
            ),
        ]

        finance_data = MockRecord(
            {
                "total_invoiced": 150000.0,
                "total_paid": 100000.0,
                "total_due": 50000.0,
            }
        )

        mock_db_conn.fetchrow_result = lambda q, *a: (
            account_data if "LIMIT 1" in q else finance_data
        )
        mock_db_conn.fetch_results = projects_data

        # Act
        response = await get_client_portal(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            cache=mock_cache,
        )

        # Assert
        assert len(response.projects) == 3
        assert response.projects_active == 2
        assert response.projects_completed == 1

    @pytest.mark.asyncio
    async def test_get_client_portal_uses_cache(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
        mock_cache,
    ):
        """Repeat calls with same parameters should read from cache."""
        client_id = sample_client_portal_data["account"]["account_id"]

        def fetchrow_router(query: str, *args):
            if "LIMIT 1" in query:
                return sample_client_portal_data["account"]
            if "mv_ar_aging" in query:
                return sample_client_portal_data["finance"]
            return None

        mock_db_conn.fetchrow_result = fetchrow_router
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        first_response = await get_client_portal(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            cache=mock_cache,
        )

        assert first_response.account_id == client_id
        assert mock_cache.set_calls == 1

        mock_db_conn.fetchrow_result = None
        mock_db_conn.fetch_results = []
        mock_db_conn.fetchrow_called_with.clear()
        mock_db_conn.fetch_called_with.clear()

        cached_response = await get_client_portal(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
            cache=mock_cache,
        )

        assert cached_response.account_id == client_id
        assert len(mock_db_conn.fetch_called_with) == 0
        assert len(mock_db_conn.fetchrow_called_with) == 0
        assert mock_cache.get_calls >= 2

    @pytest.mark.asyncio
    async def test_get_client_portal_financial_summary(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
    ):
        """Test financial summary is included."""
        # Arrange
        client_id = sample_client_portal_data["account"]["account_id"]

        mock_db_conn.fetchrow_result = lambda q, *a: (
            sample_client_portal_data["account"]
            if "LIMIT 1" in q
            else sample_client_portal_data["finance"]
        )
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        response = await get_client_portal(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert
        assert response.total_invoiced == 100000.0
        assert response.total_paid == 70000.0
        assert response.total_due == 30000.0

    @pytest.mark.asyncio
    async def test_get_client_portal_no_finance_data(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
    ):
        """Test client portal with no finance data."""
        # Arrange
        client_id = sample_client_portal_data["account"]["account_id"]

        mock_db_conn.fetchrow_result = lambda q, *a: (
            sample_client_portal_data["account"] if "LIMIT 1" in q else None
        )
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        response = await get_client_portal(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert - should default to 0.0
        assert response.total_invoiced == 0.0
        assert response.total_paid == 0.0
        assert response.total_due == 0.0

    @pytest.mark.asyncio
    async def test_get_client_portal_projects_sorted_by_status(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
    ):
        """Test projects are sorted by status (active first)."""
        # Arrange
        client_id = sample_client_portal_data["account"]["account_id"]

        mock_db_conn.fetchrow_result = lambda q, *a: (
            sample_client_portal_data["account"]
            if "LIMIT 1" in q
            else sample_client_portal_data["finance"]
        )
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        await get_client_portal(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert - verify ORDER BY clause
        projects_query = mock_db_conn.fetch_called_with[0][0]
        assert "ORDER BY" in projects_query
        assert "CASE status" in projects_query


class TestGetClientProjects:
    """Tests for GET /clients/{client_id}/projects endpoint."""

    @pytest.mark.asyncio
    async def test_get_client_projects_success(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
    ):
        """Test successful client projects retrieval."""
        # Arrange
        client_id = sample_client_portal_data["account"]["account_id"]
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        response = await get_client_projects(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert
        assert len(response) == 1
        assert response[0].project_name == "Website Redesign"
        assert response[0].status == "active"
        assert response[0].health_status == "green"

        # Verify authorization
        mock_permission_service.authorize.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_client_projects_empty(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
    ):
        """Test client projects with no results."""
        # Arrange
        client_id = uuid4()
        mock_db_conn.fetch_results = []

        # Act
        response = await get_client_projects(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert
        assert len(response) == 0

    @pytest.mark.asyncio
    async def test_get_client_projects_client_can_only_see_own(
        self,
        mock_db_conn,
        mock_permission_service,
        sample_client_portal_data,
    ):
        """Test client user can only access their own projects."""
        # Arrange
        from libs.auth.rbac import Actor

        client_id = sample_client_portal_data["account"]["account_id"]
        actor = Actor(
            user_id=uuid4(),
            role="client",
            account_id=client_id,
            client_id=str(client_id),
        )

        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        response = await get_client_projects(
            client_id=client_id,
            actor=actor,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert
        assert len(response) == 1

    @pytest.mark.asyncio
    async def test_get_client_projects_client_cannot_see_other_account(
        self,
        mock_db_conn,
        mock_permission_service,
    ):
        """Test client user cannot access another account's projects."""
        # Arrange
        from libs.auth.rbac import Actor

        client_id = uuid4()
        different_account_id = uuid4()

        actor = Actor(
            user_id=uuid4(),
            role="client",
            account_id=different_account_id,
            client_id=str(different_account_id),
        )

        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            await get_client_projects(
                client_id=client_id,
                actor=actor,
                conn=mock_db_conn,
                permissions=mock_permission_service,
            )

        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_get_client_projects_authorization_failure(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service_deny,
    ):
        """Test authorization failure returns 403."""
        # Arrange
        client_id = uuid4()

        # Act & Assert
        with pytest.raises(AuthorizationError):
            await get_client_projects(
                client_id=client_id,
                actor=mock_actor_admin,
                conn=mock_db_conn,
                permissions=mock_permission_service_deny,
            )

    @pytest.mark.asyncio
    async def test_get_client_projects_sorted_by_update(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
    ):
        """Test projects are sorted by last update."""
        # Arrange
        client_id = sample_client_portal_data["account"]["account_id"]
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        await get_client_projects(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert - verify ORDER BY clause
        query = mock_db_conn.fetch_called_with[0][0]
        assert "ORDER BY last_update_at DESC" in query

    @pytest.mark.asyncio
    async def test_get_client_projects_includes_all_metrics(
        self,
        mock_db_conn,
        mock_actor_admin,
        mock_permission_service,
        sample_client_portal_data,
    ):
        """Test all project metrics are included."""
        # Arrange
        client_id = sample_client_portal_data["account"]["account_id"]
        mock_db_conn.fetch_results = sample_client_portal_data["projects"]

        # Act
        response = await get_client_projects(
            client_id=client_id,
            actor=mock_actor_admin,
            conn=mock_db_conn,
            permissions=mock_permission_service,
        )

        # Assert
        project = response[0]
        assert project.deliverables_total == 10
        assert project.deliverables_approved == 7
        assert project.invoices_total == 3
        assert project.invoices_paid == 2
        assert project.completion_percentage == 75.0
        assert project.recent_deliverables == []  # Empty until implemented
