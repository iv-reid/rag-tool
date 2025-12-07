"""Shared test fixtures for Read API tests."""

from __future__ import annotations

from typing import Any, AsyncIterator
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from libs.auth.rbac import Actor
from services.api_read.main import app


class MockConnection:
    """Mock asyncpg connection for testing."""

    def __init__(self):
        self.fetch_results = []
        self.fetchrow_result = None
        self.fetchval_result = None
        self.fetch_called_with = []
        self.fetchrow_called_with = []
        self.fetchval_called_with = []

    async def fetch(self, query: str, *args):
        """Mock fetch method."""
        self.fetch_called_with.append((query, args))
        if callable(self.fetch_results):
            return self.fetch_results(query, *args)
        return self.fetch_results

    async def fetchrow(self, query: str, *args):
        """Mock fetchrow method."""
        self.fetchrow_called_with.append((query, args))
        if callable(self.fetchrow_result):
            return self.fetchrow_result(query, *args)
        return self.fetchrow_result

    async def fetchval(self, query: str, *args):
        """Mock fetchval method."""
        self.fetchval_called_with.append((query, args))
        if callable(self.fetchval_result):
            return self.fetchval_result(query, *args)
        return self.fetchval_result


class MockRecord(dict):
    """Mock asyncpg Record (behaves like dict but with attribute access)."""

    def __getitem__(self, key):
        return dict.__getitem__(self, key)

    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError:
            raise AttributeError(f"Record has no attribute '{key}'")


@pytest.fixture
def mock_db_conn():
    """Provide a mock database connection."""
    return MockConnection()


@pytest.fixture
def mock_actor_admin():
    """Provide an admin actor."""
    return Actor(
        user_id=uuid4(),
        role="admin",
        account_id=uuid4(),
        client_id=None,
    )


@pytest.fixture
def mock_actor_sales():
    """Provide a sales actor."""
    return Actor(
        user_id=uuid4(),
        role="sales",
        account_id=uuid4(),
        client_id=None,
    )


@pytest.fixture
def mock_actor_client():
    """Provide a client actor."""
    account_id = uuid4()
    return Actor(
        user_id=uuid4(),
        role="client",
        account_id=account_id,
        client_id=str(account_id),
    )


@pytest.fixture
def mock_actor_finance():
    """Provide a finance actor."""
    return Actor(
        user_id=uuid4(),
        role="finance",
        account_id=uuid4(),
        client_id=None,
    )


@pytest.fixture
def mock_actor_pm():
    """Provide a project manager actor."""
    return Actor(
        user_id=uuid4(),
        role="project_manager",
        account_id=uuid4(),
        client_id=None,
    )


@pytest.fixture
def mock_permission_service():
    """Provide a mock permission service."""
    service = AsyncMock()
    service.authorize = AsyncMock()
    service.check = AsyncMock(return_value=True)
    return service


@pytest.fixture
def mock_permission_service_deny():
    """Provide a mock permission service that denies all requests."""
    from libs.domain.exceptions import AuthorizationError

    service = AsyncMock()
    service.authorize = AsyncMock(side_effect=AuthorizationError("Access denied"))
    service.check = AsyncMock(return_value=False)
    return service


@pytest.fixture
def override_get_db_connection(mock_db_conn):
    """Override database connection dependency."""

    async def _override():
        yield mock_db_conn

    return _override


@pytest.fixture
def override_get_actor(mock_actor_admin):
    """Override actor dependency."""

    async def _override():
        return mock_actor_admin

    return _override


@pytest.fixture
def override_get_permission_service(mock_permission_service):
    """Override permission service dependency."""

    def _override():
        return mock_permission_service

    return _override


class DummyCache:
    """In-memory cache used for testing cache behaviour."""

    def __init__(self):
        self.store: dict[str, Any] = {}
        self.get_calls = 0
        self.set_calls = 0

    async def get(self, key: str) -> Any:
        self.get_calls += 1
        return self.store.get(key)

    async def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        self.set_calls += 1
        self.store[key] = value


@pytest.fixture
def mock_cache():
    """Provide a dummy cache instance."""
    return DummyCache()


# Sample data fixtures
@pytest.fixture
def sample_pipeline_data():
    """Sample pipeline data."""
    opportunity_id = uuid4()
    account_id = uuid4()

    return [
        MockRecord(
            {
                "opportunity_id": opportunity_id,
                "account_id": account_id,
                "account_name": "Acme Corp",
                "client_name": "Acme Corporation",
                "title": "Website Redesign",
                "stage": "proposal",
                "estimated_value": 50000.0,
                "probability": 75,
                "pipeline_value": 37500.0,
                "days_in_stage": 5,
                "last_action_at": "2025-10-15T10:30:00",
                "created_at": "2025-10-10T09:00:00",
            }
        ),
        MockRecord(
            {
                "opportunity_id": uuid4(),
                "account_id": account_id,
                "account_name": "Acme Corp",
                "client_name": "Acme Corporation",
                "title": "Mobile App Development",
                "stage": "discovery",
                "estimated_value": 100000.0,
                "probability": 25,
                "pipeline_value": 25000.0,
                "days_in_stage": 12,
                "last_action_at": "2025-10-14T14:20:00",
                "created_at": "2025-10-01T11:00:00",
            }
        ),
    ]


@pytest.fixture
def sample_project_health_data():
    """Sample project health data."""
    project_id = uuid4()
    account_id = uuid4()

    return MockRecord(
        {
            "project_id": project_id,
            "project_name": "Acme Website Redesign",
            "account_id": account_id,
            "client_name": "Acme Corporation",
            "status": "active",
            "health_status": "green",
            "health_score": 85,
            "tasks_total": 20,
            "tasks_completed": 15,
            "tasks_in_progress": 3,
            "completion_percentage": 75.0,
            "days_elapsed": 30,
            "days_total": 60,
            "schedule_percentage": 50.0,
            "is_on_schedule": True,
            "high_risks_open": 0,
            "total_risks_open": 1,
            "risk_score": 10,
            "last_update_at": "2025-10-20T15:30:00",
            "last_deliverable_at": "2025-10-18T10:00:00",
            "start_date": "2025-09-20",
            "planned_end_date": "2025-11-20",
            "actual_end_date": None,
        }
    )


@pytest.fixture
def sample_ar_aging_data():
    """Sample AR aging data."""
    account_id = uuid4()

    return [
        MockRecord(
            {
                "account_id": account_id,
                "account_name": "Acme Corp",
                "client_name": "Acme Corporation",
                "total_invoiced": 100000.0,
                "total_paid": 70000.0,
                "total_due": 30000.0,
                "overdue_amount": 5000.0,
                "oldest_invoice_days": 45,
                "invoice_count": 5,
                "unpaid_invoice_count": 2,
                "days_0_30": 25000.0,
                "days_31_60": 5000.0,
                "days_61_90": 0.0,
                "days_over_90": 0.0,
            }
        ),
    ]


@pytest.fixture
def sample_client_portal_data():
    """Sample client portal data."""
    account_id = uuid4()
    project_id = uuid4()

    return {
        "account": MockRecord(
            {
                "account_id": account_id,
                "account_name": "Acme Corp",
                "client_name": "Acme Corporation",
            }
        ),
        "projects": [
            MockRecord(
                {
                    "project_id": project_id,
                    "project_name": "Website Redesign",
                    "status": "active",
                    "health_status": "green",
                    "completion_percentage": 75.0,
                    "start_date": "2025-09-20",
                    "planned_end_date": "2025-11-20",
                    "last_update_at": "2025-10-20T15:30:00",
                    "deliverables_total": 10,
                    "deliverables_approved": 7,
                    "invoices_total": 3,
                    "invoices_paid": 2,
                }
            ),
        ],
        "finance": MockRecord(
            {
                "total_invoiced": 100000.0,
                "total_paid": 70000.0,
                "total_due": 30000.0,
            }
        ),
    }
