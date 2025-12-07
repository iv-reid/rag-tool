"""
Unit tests for health check endpoint.

Following TDD principles:
- Tests written before implementation
- Tests are independent and isolated
- Tests verify behavior, not implementation
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch

from api.app import app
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


def test_health_check_success(client, mock_repository):
    """Test health check returns 200 when database is healthy."""
    # Arrange
    mock_repository.health_check.return_value = True

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "healthy"
    assert data["service"] == "api"


def test_health_check_database_unhealthy(client, mock_repository):
    """Test health check returns 503 when database is unhealthy."""
    # Arrange
    mock_repository.health_check.return_value = False

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 503
    data = response.json()
    assert "detail" in data
    assert data["detail"]["status"] == "unhealthy"
    assert data["detail"]["database"] == "unhealthy"


def test_health_check_database_error(client, mock_repository):
    """Test health check returns 503 when database check raises error."""
    # Arrange
    from api.ports.repository import RepositoryError
    mock_repository.health_check.side_effect = RepositoryError("Connection failed")

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 503
    data = response.json()
    assert "detail" in data
    assert data["detail"]["status"] == "unhealthy"
    assert data["detail"]["database"] == "error"


def test_health_check_includes_correlation_id(client, mock_repository):
    """Test health check includes correlation ID in response."""
    # Arrange
    mock_repository.health_check.return_value = True
    correlation_id = "test-correlation-123"

    # Act
    response = client.get("/health", headers={"X-Request-ID": correlation_id})

    # Assert
    assert response.headers["X-Request-ID"] == correlation_id
