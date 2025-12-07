"""
Unit tests for items endpoint.

Testing the handler layer in isolation using mocks.
"""

import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from api.app import app
from api.domain.models import Item
from api.adapters.materialize_repository import MaterializeRepository


@pytest.fixture
def mock_repository():
    """Mock repository for testing."""
    repo = MagicMock(spec=MaterializeRepository)
    return repo


@pytest.fixture
def client(mock_repository):
    """Test client with mocked repository."""
    def override_get_repository():
        return mock_repository

    app.dependency_overrides.clear()
    from api.app import get_repository
    app.dependency_overrides[get_repository] = override_get_repository

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def sample_item():
    """Sample item for testing."""
    return Item(
        id="test-item-1",
        parent_id="root",
        path="/content/test",
        kind="page",
        metadata={"title": "Test Page", "lang": "en"},
        payload={"body": "<h1>Test</h1>"},
        version=1,
        ts=datetime(2025, 10, 19, 12, 0, 0),
    )


def test_get_items_no_filters(client, mock_repository, sample_item):
    """Test getting items without filters returns all items."""
    # Arrange
    mock_repository.find_items.return_value = [sample_item]

    # Act
    response = client.get("/items")

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == "test-item-1"
    assert data["items"][0]["kind"] == "page"
    assert data["count"] == 1


def test_get_items_with_kind_filter(client, mock_repository, sample_item):
    """Test filtering items by kind."""
    # Arrange
    mock_repository.find_items.return_value = [sample_item]

    # Act
    response = client.get("/items?kind=page")

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["filters"]["kind"] == "page"
    mock_repository.find_items.assert_called_once()
    call_args = mock_repository.find_items.call_args[0][0]
    assert call_args.kind == "page"


def test_get_items_with_path_prefix_filter(client, mock_repository, sample_item):
    """Test filtering items by path prefix."""
    # Arrange
    mock_repository.find_items.return_value = [sample_item]

    # Act
    response = client.get("/items?path_prefix=/content")

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["filters"]["path_prefix"] == "/content"
    call_args = mock_repository.find_items.call_args[0][0]
    assert call_args.path_prefix == "/content"


def test_get_items_with_custom_limit(client, mock_repository):
    """Test custom limit parameter."""
    # Arrange
    mock_repository.find_items.return_value = []

    # Act
    response = client.get("/items?limit=50")

    # Assert
    assert response.status_code == 200
    call_args = mock_repository.find_items.call_args[0][0]
    assert call_args.limit == 50


def test_get_items_limit_validation(client, mock_repository):
    """Test limit validation rejects invalid values."""
    # Act - limit too high
    response = client.get("/items?limit=2000")

    # Assert
    assert response.status_code == 422  # Validation error


def test_get_items_repository_error(client, mock_repository):
    """Test error handling when repository fails."""
    # Arrange
    from api.ports.repository import RepositoryError
    mock_repository.find_items.side_effect = RepositoryError("Database error")

    # Act
    response = client.get("/items")

    # Assert
    assert response.status_code == 500
    data = response.json()
    assert "correlation_id" in data


def test_get_items_returns_timestamp_as_iso(client, mock_repository, sample_item):
    """Test that timestamps are serialized as ISO strings."""
    # Arrange
    mock_repository.find_items.return_value = [sample_item]

    # Act
    response = client.get("/items")

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["items"][0]["ts"] == "2025-10-19T12:00:00"


def test_get_items_empty_result(client, mock_repository):
    """Test handling of empty results."""
    # Arrange
    mock_repository.find_items.return_value = []

    # Act
    response = client.get("/items")

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["count"] == 0
