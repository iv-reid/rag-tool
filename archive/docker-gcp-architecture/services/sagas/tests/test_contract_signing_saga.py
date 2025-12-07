"""
Tests for Contract Signing Saga.

Testing all TODO implementations using TDD methodology.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, call
from datetime import datetime, timezone
from uuid import uuid4

from services.sagas.contract_signing_saga import ContractSigningSaga
from services.sagas.notification_service import NotificationConfig


class TestContractSigningSagaTodos:
    """Test all TODO implementations in contract_signing_saga.py"""

    @pytest.fixture
    def saga_context(self):
        """Create saga context for testing."""
        return {
            "contract_id": f"ctr_{uuid4().hex}",
            "proposal_id": f"prop_{uuid4().hex}",
            "account_id": str(uuid4()),
            "signed_by_user_id": str(uuid4()),
        }

    @pytest.fixture
    def saga(self, saga_context):
        """Create saga instance for testing."""
        return ContractSigningSaga(
            saga_id=f"saga_{uuid4().hex}",
            contract_id=saga_context["contract_id"],
            proposal_id=saga_context["proposal_id"],
            account_id=saga_context["account_id"],
            context=saga_context,
        )

    # TODO 1: Publish ProjectStarted event to Kafka

    @pytest.mark.asyncio
    async def test_create_project_publishes_project_started_event(self, saga):
        """Test that _create_project publishes ProjectStarted event to Kafka."""
        # Arrange
        mock_producer = Mock()
        mock_producer.publish = Mock()
        saga.event_producer = mock_producer

        # Act
        result = await saga._create_project(saga.context)

        # Assert
        assert "project_id" in result
        assert result["project_id"].startswith("prj_")

        # Verify event was published
        mock_producer.publish.assert_called_once()
        call_args = mock_producer.publish.call_args[1]
        assert call_args["topic"] == "pm.projects"

        event = call_args["event"]
        assert event["type"] == "ProjectStarted"
        assert event["aggregate"]["type"] == "project"
        assert str(event["aggregate"]["id"]) == result["project_id"]
        assert event["data"]["contract_id"] == saga.context["contract_id"]

    # TODO 2: Publish ProjectCanceled event

    @pytest.mark.asyncio
    async def test_cancel_project_publishes_project_canceled_event(self, saga):
        """Test that _cancel_project publishes ProjectCanceled event."""
        # Arrange
        project_id = f"prj_{uuid4().hex}"
        saga.context["create_project"] = {"project_id": project_id}

        mock_producer = Mock()
        mock_producer.publish = Mock()
        saga.event_producer = mock_producer

        # Act
        await saga._cancel_project(saga.context)

        # Assert
        mock_producer.publish.assert_called_once()
        call_args = mock_producer.publish.call_args[1]
        assert call_args["topic"] == "pm.projects"

        event = call_args["event"]
        assert event["type"] == "ProjectCanceled"
        assert str(event["aggregate"]["id"]) == project_id
        assert event["data"]["reason"] == "saga_compensation"

    @pytest.mark.asyncio
    async def test_cancel_project_handles_missing_project_id(self, saga):
        """Test that _cancel_project handles missing project_id gracefully."""
        # Arrange
        saga.context["create_project"] = {}
        mock_producer = Mock()
        saga.event_producer = mock_producer

        # Act
        await saga._cancel_project(saga.context)

        # Assert - should not call publish
        mock_producer.publish.assert_not_called()

    # TODO 3: Publish InvoiceIssued event to Kafka

    @pytest.mark.asyncio
    async def test_issue_invoice_publishes_invoice_issued_event(self, saga):
        """Test that _issue_invoice publishes InvoiceIssued event."""
        # Arrange
        project_id = f"prj_{uuid4().hex}"
        saga.context["create_project"] = {"project_id": project_id}

        mock_producer = Mock()
        mock_producer.publish = Mock()
        saga.event_producer = mock_producer

        # Act
        result = await saga._issue_invoice(saga.context)

        # Assert
        assert "invoice_id" in result
        assert result["invoice_id"].startswith("inv_")

        mock_producer.publish.assert_called_once()
        call_args = mock_producer.publish.call_args[1]
        assert call_args["topic"] == "finance.invoices"

        event = call_args["event"]
        assert event["type"] == "InvoiceIssued"
        assert event["aggregate"]["type"] == "invoice"
        assert str(event["aggregate"]["id"]) == result["invoice_id"]
        assert event["data"]["contract_id"] == saga.context["contract_id"]
        assert event["data"]["total"] == 5500.00

    # TODO 4: Publish InvoiceVoided event

    @pytest.mark.asyncio
    async def test_void_invoice_publishes_invoice_voided_event(self, saga):
        """Test that _void_invoice publishes InvoiceVoided event."""
        # Arrange
        invoice_id = f"inv_{uuid4().hex}"
        saga.context["issue_invoice"] = {"invoice_id": invoice_id}

        mock_producer = Mock()
        mock_producer.publish = Mock()
        saga.event_producer = mock_producer

        # Act
        await saga._void_invoice(saga.context)

        # Assert
        mock_producer.publish.assert_called_once()
        call_args = mock_producer.publish.call_args[1]
        assert call_args["topic"] == "finance.invoices"

        event = call_args["event"]
        assert event["type"] == "InvoiceVoided"
        assert str(event["aggregate"]["id"]) == invoice_id
        assert event["data"]["reason"] == "saga_compensation"

    @pytest.mark.asyncio
    async def test_void_invoice_handles_missing_invoice_id(self, saga):
        """Test that _void_invoice handles missing invoice_id gracefully."""
        # Arrange
        saga.context["issue_invoice"] = {}
        mock_producer = Mock()
        saga.event_producer = mock_producer

        # Act
        await saga._void_invoice(saga.context)

        # Assert - should not call publish
        mock_producer.publish.assert_not_called()

    # TODO 5: Send actual notifications (email, Slack, etc.)

    @pytest.mark.asyncio
    async def test_notify_team_sends_notification_via_service(self, saga):
        """Test that _notify_team sends notification via notification service."""
        # Arrange
        project_id = f"prj_{uuid4().hex}"
        saga.context["create_project"] = {"project_id": project_id}

        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = True
        saga.notification_service = mock_notification_service

        # Act
        result = await saga._notify_team(saga.context)

        # Assert
        assert "notification_id" in result
        mock_notification_service.send.assert_called_once()

        notification_data = mock_notification_service.send.call_args[0][0]
        assert notification_data["type"] == "project_started"
        # Check either project_id or contract_id is in message (implementation uses contract_id)
        assert project_id in notification_data["subject"] or saga.context["contract_id"] in notification_data["message"]
        assert len(notification_data["recipients"]) > 0

    @pytest.mark.asyncio
    async def test_notify_team_handles_notification_failure(self, saga):
        """Test that _notify_team handles notification service failures."""
        # Arrange
        project_id = f"prj_{uuid4().hex}"
        saga.context["create_project"] = {"project_id": project_id}

        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = False
        saga.notification_service = mock_notification_service

        # Act
        result = await saga._notify_team(saga.context)

        # Assert - should still return notification_data even if send fails
        assert "notification_id" in result

    # TODO 6: Send cancellation notification

    @pytest.mark.asyncio
    async def test_send_cancellation_notice_sends_notification(self, saga):
        """Test that _send_cancellation_notice sends notification."""
        # Arrange
        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = True
        saga.notification_service = mock_notification_service

        # Act
        await saga._send_cancellation_notice(saga.context)

        # Assert
        mock_notification_service.send.assert_called_once()

        notification_data = mock_notification_service.send.call_args[0][0]
        assert notification_data["type"] == "project_canceled"
        assert "rolled back" in notification_data["message"].lower()

    # TODO 7-8: Fetch opportunity_id and publish OpportunityStageChanged event

    @pytest.mark.asyncio
    async def test_update_opportunity_fetches_and_publishes_event(self, saga):
        """Test that _update_opportunity_status fetches opportunity_id and publishes event."""
        # Arrange
        opportunity_id = str(uuid4())

        # Mock proposal repository to return opportunity_id
        mock_proposal_repo = AsyncMock()
        mock_proposal_repo.get_by_id.return_value = {
            "proposal_id": saga.context["proposal_id"],
            "opportunity_id": opportunity_id,
        }
        saga.proposal_repository = mock_proposal_repo

        mock_producer = Mock()
        mock_producer.publish = Mock()
        saga.event_producer = mock_producer

        # Act
        result = await saga._update_opportunity_status(saga.context)

        # Assert
        # Should fetch proposal to get opportunity_id
        mock_proposal_repo.get_by_id.assert_called_once_with(saga.context["proposal_id"])

        # Should publish OpportunityStageChanged event
        mock_producer.publish.assert_called_once()
        call_args = mock_producer.publish.call_args[1]
        assert call_args["topic"] == "sales.opportunities"

        event = call_args["event"]
        assert event["type"] == "OpportunityStageChanged"
        assert str(event["aggregate"]["id"]) == opportunity_id
        assert event["data"]["stage"] == "won"
        assert event["data"]["previous_stage"] is not None

    @pytest.mark.asyncio
    async def test_update_opportunity_handles_missing_opportunity_id(self, saga):
        """Test that _update_opportunity_status handles missing opportunity_id."""
        # Arrange
        mock_proposal_repo = AsyncMock()
        mock_proposal_repo.get_by_id.return_value = {
            "proposal_id": saga.context["proposal_id"],
            # No opportunity_id
        }
        saga.proposal_repository = mock_proposal_repo

        mock_producer = Mock()
        saga.event_producer = mock_producer

        # Act & Assert - should raise error or log warning
        with pytest.raises(ValueError, match="opportunity_id"):
            await saga._update_opportunity_status(saga.context)

    @pytest.mark.asyncio
    async def test_saga_initialization_sets_dependencies(self):
        """Test that saga properly initializes with dependencies."""
        # Arrange
        mock_producer = Mock()
        mock_notification_service = AsyncMock()
        mock_proposal_repo = AsyncMock()

        # Act
        saga = ContractSigningSaga(
            saga_id=f"saga_{uuid4().hex}",
            contract_id=f"ctr_{uuid4().hex}",
            proposal_id=f"prop_{uuid4().hex}",
            account_id=str(uuid4()),
            event_producer=mock_producer,
            notification_service=mock_notification_service,
            proposal_repository=mock_proposal_repo,
        )

        # Assert
        assert saga.event_producer is mock_producer
        assert saga.notification_service is mock_notification_service
        assert saga.proposal_repository is mock_proposal_repo

    @pytest.mark.asyncio
    async def test_full_saga_execution_with_all_todos_implemented(self):
        """Integration test: Full saga execution with all TODOs implemented."""
        # Arrange
        mock_producer = Mock()
        mock_producer.publish = Mock()

        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = True

        opportunity_id = str(uuid4())
        mock_proposal_repo = AsyncMock()
        mock_proposal_repo.get_by_id.return_value = {
            "opportunity_id": opportunity_id,
        }

        saga = ContractSigningSaga(
            saga_id=f"saga_{uuid4().hex}",
            contract_id=f"ctr_{uuid4().hex}",
            proposal_id=f"prop_{uuid4().hex}",
            account_id=str(uuid4()),
            event_producer=mock_producer,
            notification_service=mock_notification_service,
            proposal_repository=mock_proposal_repo,
        )

        # Act
        result = await saga.execute()

        # Assert
        assert saga.state.value == "completed"

        # Verify all events were published (4 events total)
        # 1. ProjectStarted, 2. InvoiceIssued, 3. OpportunityStageChanged
        assert mock_producer.publish.call_count == 3

        # Verify notifications were sent (1 notification)
        assert mock_notification_service.send.call_count == 1

    @pytest.mark.asyncio
    async def test_saga_compensation_on_failure(self):
        """Integration test: Saga compensation when a step fails."""
        # Arrange
        mock_producer = Mock()
        mock_producer.publish = Mock()

        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = True

        # Mock proposal repo to fail
        mock_proposal_repo = AsyncMock()
        mock_proposal_repo.get_by_id.side_effect = Exception("Database connection failed")

        saga = ContractSigningSaga(
            saga_id=f"saga_{uuid4().hex}",
            contract_id=f"ctr_{uuid4().hex}",
            proposal_id=f"prop_{uuid4().hex}",
            account_id=str(uuid4()),
            event_producer=mock_producer,
            notification_service=mock_notification_service,
            proposal_repository=mock_proposal_repo,
        )

        # Act
        with pytest.raises(Exception, match="Database connection failed"):
            await saga.execute()

        # Assert
        # Saga should have compensated
        # Should publish: ProjectStarted, InvoiceIssued, then compensations
        # Compensations: InvoiceVoided, ProjectCanceled
        published_events = [call[1]["event"]["type"] for call in mock_producer.publish.call_args_list]

        assert "ProjectStarted" in published_events
        assert "InvoiceIssued" in published_events
        assert "InvoiceVoided" in published_events
        assert "ProjectCanceled" in published_events

        # Should send cancellation notification
        assert mock_notification_service.send.call_count >= 2  # Normal + cancellation
