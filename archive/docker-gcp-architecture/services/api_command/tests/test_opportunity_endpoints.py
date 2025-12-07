"""Integration tests for Opportunity endpoints.

Tests business rule enforcement, stage transitions, and authorization.
"""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_create_opportunity_success(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict, event_store):
    """Test successful opportunity creation."""
    # Act
    response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)

    # Assert
    assert response.status_code == 201
    data = response.json()
    assert "opportunity_id" in data
    assert data["name"] == sample_opportunity_data["name"]
    assert data["stage"] == "Prospecting"
    assert data["probability"] == 25

    # Verify event
    events = event_store.producer.get_events_by_type("OpportunityCreated")
    assert len(events) == 1
    assert events[0]["data"]["name"] == sample_opportunity_data["name"]
    assert events[0]["data"]["amount"]["amount"] == 50000.00
    assert events[0]["data"]["amount"]["currency"] == "USD"


@pytest.mark.integration
def test_create_opportunity_client_role_forbidden(test_client: TestClient, client_headers: dict, sample_opportunity_data: dict):
    """Test that client role cannot create opportunities."""
    # Act
    response = test_client.post("/opportunities", json=sample_opportunity_data, headers=client_headers)

    # Assert
    assert response.status_code == 403


@pytest.mark.integration
def test_advance_opportunity_stage_success(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict, event_store):
    """Test advancing opportunity through sales stages."""
    # Arrange - create opportunity
    create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
    opp_id = create_response.json()["opportunity_id"]
    event_store.producer.clear()

    # Act - advance from Prospecting → Qualified
    advance_data = {"new_stage": "Qualified"}
    response = test_client.post(f"/opportunities/{opp_id}/advance", json=advance_data, headers=sales_headers)

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["stage"] == "Qualified"

    # Verify event
    events = event_store.producer.get_events_by_type("OpportunityStageAdvanced")
    assert len(events) == 1
    assert events[0]["data"]["old_stage"] == "Prospecting"
    assert events[0]["data"]["new_stage"] == "Qualified"


@pytest.mark.integration
def test_advance_opportunity_invalid_transition(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict):
    """Test that invalid stage transitions are rejected."""
    # Arrange - create opportunity in Prospecting stage
    create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
    opp_id = create_response.json()["opportunity_id"]

    # Act - try to skip from Prospecting → Won (invalid)
    advance_data = {"new_stage": "Won"}
    response = test_client.post(f"/opportunities/{opp_id}/advance", json=advance_data, headers=sales_headers)

    # Assert
    assert response.status_code == 400
    data = response.json()
    assert "stage" in data.get("detail", "").lower() or "transition" in data.get("detail", "").lower()


@pytest.mark.integration
def test_advance_opportunity_through_full_pipeline(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict, event_store):
    """Test advancing opportunity through complete sales pipeline."""
    # Arrange - create opportunity
    create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
    opp_id = create_response.json()["opportunity_id"]
    event_store.producer.clear()

    # Act - advance through all stages
    stages = ["Qualified", "Proposal", "Negotiation", "Won"]
    for stage in stages:
        response = test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": stage}, headers=sales_headers)
        assert response.status_code == 200, f"Failed to advance to {stage}"

    # Assert - verify final state
    final_response = test_client.get(f"/opportunities/{opp_id}", headers=sales_headers)
    assert final_response.json()["stage"] == "Won"

    # Verify events emitted for each transition
    events = event_store.producer.get_events_by_type("OpportunityStageAdvanced")
    assert len(events) == 4
    assert [e["data"]["new_stage"] for e in events] == stages


@pytest.mark.integration
def test_advance_opportunity_cannot_repeat_stage(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict):
    """Test that repeating the same stage is not allowed."""
    # Arrange
    create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
    opp_id = create_response.json()["opportunity_id"]

    # Act - try to advance to same stage
    response = test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": "Prospecting"}, headers=sales_headers)

    # Assert
    assert response.status_code == 400


@pytest.mark.integration
def test_create_opportunity_validates_probability_range(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict):
    """Test that probability must be between 0 and 100."""
    # Arrange - invalid probability
    invalid_data = {**sample_opportunity_data, "probability": 150}

    # Act
    response = test_client.post("/opportunities", json=invalid_data, headers=sales_headers)

    # Assert
    assert response.status_code == 422  # Validation error


@pytest.mark.integration
def test_create_opportunity_validates_positive_amount(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict):
    """Test that amount must be positive."""
    # Arrange - negative amount
    invalid_data = {**sample_opportunity_data, "amount": -1000.00}

    # Act
    response = test_client.post("/opportunities", json=invalid_data, headers=sales_headers)

    # Assert
    assert response.status_code == 422


@pytest.mark.integration
def test_opportunity_events_contain_correlation_id(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict, event_store):
    """Test that all opportunity events have correlation IDs for tracing."""
    # Act - create and advance
    create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
    opp_id = create_response.json()["opportunity_id"]
    test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": "Qualified"}, headers=sales_headers)

    # Assert - all events have correlation IDs
    all_events = [event for _, event, _ in event_store.producer.published]
    assert all(event.get("correlation_id") is not None for event in all_events)


@pytest.mark.integration
def test_advance_opportunity_viewer_role_forbidden(test_client: TestClient, sales_headers: dict, unauthorized_headers: dict, sample_opportunity_data: dict):
    """Test that viewer role cannot advance opportunities."""
    # Arrange - create as sales
    create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
    opp_id = create_response.json()["opportunity_id"]

    # Act - try to advance as viewer
    response = test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": "Qualified"}, headers=unauthorized_headers)

    # Assert
    assert response.status_code == 403


@pytest.mark.integration
def test_opportunity_aggregate_version_increments(test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict, event_store):
    """Test that aggregate version increments correctly."""
    # Arrange
    create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
    opp_id = create_response.json()["opportunity_id"]

    # Get creation event version
    create_event = event_store.producer.get_events_by_type("OpportunityCreated")[0]
    assert create_event["aggregate"]["version"] == 1

    event_store.producer.clear()

    # Act - advance stage
    test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": "Qualified"}, headers=sales_headers)

    # Assert - version incremented
    advance_event = event_store.producer.get_events_by_type("OpportunityStageAdvanced")[0]
    assert advance_event["aggregate"]["version"] == 2
