"""Shared test fixtures for Command API integration tests."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from services.api_command.infra.event_store import EventStore
from services.api_command.main import app


class DummyProducer:
    """Lightweight stand-in for the Kafka producer."""

    def __init__(self) -> None:
        self.published: list[tuple[str, dict[str, Any], str | None]] = []

    def publish(self, topic: str, event: dict[str, Any], partition_key: str | None = None) -> None:
        self.published.append((topic, event, partition_key))

    def get_events_for_topic(self, topic: str) -> list[dict[str, Any]]:
        """Get all events published to a specific topic."""
        return [event for t, event, _ in self.published if t == topic]

    def get_events_by_type(self, event_type: str) -> list[dict[str, Any]]:
        """Get all events of a specific type."""
        return [event for _, event, _ in self.published if event.get("type") == event_type]

    def clear(self) -> None:
        """Clear all published events."""
        self.published.clear()


@pytest.fixture
async def event_store(tmp_path: Path) -> AsyncIterator[EventStore]:
    """Provide an isolated event store backed by a temporary SQLite database."""
    db_path = tmp_path / "events.db"
    producer = DummyProducer()
    store = EventStore(producer, db_path=db_path)
    try:
        yield store
    finally:
        await store.close()


@pytest.fixture
def test_client(event_store: EventStore) -> TestClient:
    """Test client with overridden dependencies."""

    def override_get_event_store():
        return event_store

    # Override dependencies
    app.dependency_overrides.clear()
    from services.api_command.deps import get_event_store
    app.dependency_overrides[get_event_store] = override_get_event_store

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def admin_headers() -> dict[str, str]:
    """Headers for admin user authentication."""
    return {
        "Authorization": "Bearer admin-token",
        "X-User-ID": "admin-user",
        "X-User-Role": "admin",
        "X-Account-ID": "test-account",
    }


@pytest.fixture
def sales_headers() -> dict[str, str]:
    """Headers for sales user authentication."""
    return {
        "Authorization": "Bearer sales-token",
        "X-User-ID": "sales-user",
        "X-User-Role": "sales",
        "X-Account-ID": "test-account",
    }


@pytest.fixture
def client_headers() -> dict[str, str]:
    """Headers for client user authentication."""
    return {
        "Authorization": "Bearer client-token",
        "X-User-ID": "client-user",
        "X-User-Role": "client",
        "X-Account-ID": "test-account",
        "X-Client-ID": "test-client",
    }


@pytest.fixture
def unauthorized_headers() -> dict[str, str]:
    """Headers for unauthorized user."""
    return {
        "Authorization": "Bearer viewer-token",
        "X-User-ID": "viewer-user",
        "X-User-Role": "viewer",
        "X-Account-ID": "other-account",
    }


@pytest.fixture
def sample_account_data() -> dict[str, Any]:
    """Sample account creation data."""
    return {
        "name": "Acme Corporation",
        "industry": "Technology",
        "website": "https://acme.example.com",
    }


@pytest.fixture
def sample_opportunity_data() -> dict[str, Any]:
    """Sample opportunity creation data."""
    return {
        "account_id": "acc_test",
        "name": "Website Redesign Project",
        "amount": 50000.00,
        "currency": "USD",
        "stage": "Prospecting",
        "probability": 25,
    }


@pytest.fixture
def sample_proposal_data() -> dict[str, Any]:
    """Sample proposal creation data."""
    return {
        "opportunity_id": "opp_test",
        "title": "Website Redesign Proposal",
        "content": "We propose to redesign your website with modern technologies...",
        "amount": 50000.00,
        "currency": "USD",
    }


@pytest.fixture
def sample_project_data() -> dict[str, Any]:
    """Sample project creation data."""
    return {
        "proposal_id": "prop_test",
        "name": "Acme Website Redesign",
        "description": "Complete website redesign and development",
        "budget": 50000.00,
        "currency": "USD",
    }


@pytest.fixture
def sample_invoice_data() -> dict[str, Any]:
    """Sample invoice creation data."""
    return {
        "project_id": "proj_test",
        "amount": 25000.00,
        "currency": "USD",
        "due_date": "2025-11-20",
        "line_items": [
            {
                "description": "Design Phase",
                "quantity": 1,
                "unit_price": 15000.00,
            },
            {
                "description": "Development - Deposit",
                "quantity": 1,
                "unit_price": 10000.00,
            },
        ],
    }
