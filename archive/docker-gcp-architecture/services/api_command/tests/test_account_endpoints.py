"""Integration tests for Account endpoints.

Tests the full flow: HTTP request → Command handler → Domain aggregate → Event emission
"""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_create_account_success(test_client: TestClient, admin_headers: dict, sample_account_data: dict, event_store):
    """Test successful account creation with admin role."""
    # Act
    response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)

    # Assert
    assert response.status_code == 201
    data = response.json()
    assert "account_id" in data
    assert data["name"] == sample_account_data["name"]
    assert data["industry"] == sample_account_data["industry"]

    # Verify event was emitted
    producer = event_store.producer
    events = producer.get_events_by_type("AccountCreated")
    assert len(events) == 1
    event = events[0]
    assert event["type"] == "AccountCreated"
    assert event["data"]["name"] == sample_account_data["name"]
    assert event["data"]["industry"] == sample_account_data["industry"]
    assert event["aggregate"]["type"] == "Account"
    assert event["aggregate"]["version"] == 1


@pytest.mark.integration
def test_create_account_validates_required_fields(test_client: TestClient, admin_headers: dict):
    """Test that missing required fields return 422."""
    # Arrange - missing 'name' field
    invalid_data = {
        "industry": "Technology",
    }

    # Act
    response = test_client.post("/accounts", json=invalid_data, headers=admin_headers)

    # Assert
    assert response.status_code == 422
    data = response.json()
    assert "detail" in data


@pytest.mark.integration
def test_create_account_unauthorized_without_headers(test_client: TestClient, sample_account_data: dict):
    """Test that requests without auth headers are rejected."""
    # Act
    response = test_client.post("/accounts", json=sample_account_data)

    # Assert
    assert response.status_code == 401


@pytest.mark.integration
def test_update_account_contact_success(test_client: TestClient, admin_headers: dict, sample_account_data: dict, event_store):
    """Test updating account primary contact."""
    # Arrange - create account first
    create_response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)
    account_id = create_response.json()["account_id"]
    event_store.producer.clear()  # Clear creation events

    # Act - update contact
    update_data = {"primary_contact": "owner@acme.example.com"}
    response = test_client.patch(f"/accounts/{account_id}/contact", json=update_data, headers=admin_headers)

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["primary_contact"] == "owner@acme.example.com"

    # Verify event
    events = producer.get_events_by_type("AccountContactUpdated")
    assert len(events) == 1
    assert events[0]["data"]["primary_contact"] == "owner@acme.example.com"
    assert events[0]["aggregate"]["version"] == 2  # Version incremented


@pytest.mark.integration
def test_update_account_contact_validates_email(test_client: TestClient, admin_headers: dict, sample_account_data: dict):
    """Test that invalid email addresses are rejected."""
    # Arrange
    create_response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)
    account_id = create_response.json()["account_id"]

    # Act - invalid email
    update_data = {"primary_contact": "not-an-email"}
    response = test_client.patch(f"/accounts/{account_id}/contact", json=update_data, headers=admin_headers)

    # Assert
    assert response.status_code == 400
    data = response.json()
    assert "error" in data or "detail" in data


@pytest.mark.integration
def test_update_account_contact_not_found(test_client: TestClient, admin_headers: dict):
    """Test updating contact for non-existent account."""
    # Act
    update_data = {"primary_contact": "test@example.com"}
    response = test_client.patch("/accounts/nonexistent/contact", json=update_data, headers=admin_headers)

    # Assert
    assert response.status_code == 404


@pytest.mark.integration
def test_create_account_sales_role_allowed(test_client: TestClient, sales_headers: dict, sample_account_data: dict):
    """Test that sales role can create accounts."""
    # Act
    response = test_client.post("/accounts", json=sample_account_data, headers=sales_headers)

    # Assert
    assert response.status_code == 201


@pytest.mark.integration
def test_update_account_contact_client_role_forbidden(test_client: TestClient, admin_headers: dict, client_headers: dict, sample_account_data: dict):
    """Test that client role cannot update account contact."""
    # Arrange - create account as admin
    create_response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)
    account_id = create_response.json()["account_id"]

    # Act - try to update as client
    update_data = {"primary_contact": "test@example.com"}
    response = test_client.patch(f"/accounts/{account_id}/contact", json=update_data, headers=client_headers)

    # Assert
    assert response.status_code == 403


@pytest.mark.integration
def test_account_event_contains_actor_metadata(test_client: TestClient, admin_headers: dict, sample_account_data: dict, event_store):
    """Test that emitted events contain actor information."""
    # Act
    response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)

    # Assert
    assert response.status_code == 201
    events = event_store.producer.get_events_by_type("AccountCreated")
    event = events[0]

    # Verify actor metadata
    assert "actor" in event
    assert event["actor"]["user_id"] == "admin-user"
    assert event["actor"]["role"] == "admin"

    # Verify correlation ID
    assert "correlation_id" in event
    assert event["correlation_id"] is not None


@pytest.mark.integration
def test_account_aggregate_version_tracking(test_client: TestClient, admin_headers: dict, sample_account_data: dict, event_store):
    """Test that aggregate version is properly tracked across operations."""
    # Arrange - create account
    create_response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)
    account_id = create_response.json()["account_id"]
    event_store.producer.clear()

    # Act - perform multiple updates
    test_client.patch(f"/accounts/{account_id}/contact", json={"primary_contact": "v1@example.com"}, headers=admin_headers)
    test_client.patch(f"/accounts/{account_id}/contact", json={"primary_contact": "v2@example.com"}, headers=admin_headers)
    test_client.patch(f"/accounts/{account_id}/contact", json={"primary_contact": "v3@example.com"}, headers=admin_headers)

    # Assert - verify version increments
    events = event_store.producer.get_events_by_type("AccountContactUpdated")
    assert len(events) == 3
    assert events[0]["aggregate"]["version"] == 2
    assert events[1]["aggregate"]["version"] == 3
    assert events[2]["aggregate"]["version"] == 4


@pytest.mark.integration
def test_account_idempotency_via_aggregate_id(test_client: TestClient, admin_headers: dict, sample_account_data: dict, event_store):
    """Test that operations on same account use consistent aggregate ID."""
    # Act - create account and update it
    create_response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)
    account_id = create_response.json()["account_id"]

    test_client.patch(f"/accounts/{account_id}/contact", json={"primary_contact": "test@example.com"}, headers=admin_headers)

    # Assert - all events have same aggregate ID
    all_events = event_store.producer.published
    aggregate_ids = [event[1]["aggregate"]["id"] for event in all_events]
    assert len(set(aggregate_ids)) == 1  # All same ID
    assert aggregate_ids[0] == account_id
