"""
Tests for Deliverable Workflow Saga.

Testing all TODO implementations using TDD methodology.
"""

import pytest
from unittest.mock import Mock, AsyncMock
from datetime import datetime, timezone
from uuid import uuid4

from services.sagas.deliverable_workflow import DeliverableWorkflow


class TestDeliverableWorkflowTodos:
    """Test all TODO implementations in deliverable_workflow.py"""

    @pytest.fixture
    def saga_context(self):
        """Create saga context for testing."""
        return {
            "deliverable_id": f"del_{uuid4().hex}",
            "project_id": f"prj_{uuid4().hex}",
            "account_id": str(uuid4()),
            "title": "Test Deliverable",
            "description": "Test description",
            "artifacts": [{"url": "s3://bucket/file.pdf", "type": "document"}],
        }

    @pytest.fixture
    def saga(self, saga_context):
        """Create saga instance for testing."""
        return DeliverableWorkflow(
            saga_id=f"saga_{uuid4().hex}",
            deliverable_id=saga_context["deliverable_id"],
            project_id=saga_context["project_id"],
            account_id=saga_context["account_id"],
            context=saga_context,
        )

    # TODO 1: Send actual notifications

    @pytest.mark.asyncio
    async def test_notify_reviewers_sends_notification(self, saga):
        """Test that _notify_reviewers sends notification via service."""
        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = True
        saga.notification_service = mock_notification_service

        result = await saga._notify_reviewers(saga.context)

        assert "notification_id" in result
        mock_notification_service.send.assert_called_once()
        notification_data = mock_notification_service.send.call_args[0][0]
        assert notification_data["type"] == "deliverable_submitted"

    # TODO 2: Send error notification

    @pytest.mark.asyncio
    async def test_send_error_notification_sends_notification(self, saga):
        """Test that _send_error_notification sends notification."""
        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = True
        saga.notification_service = mock_notification_service

        await saga._send_error_notification(saga.context)

        mock_notification_service.send.assert_called_once()
        notification_data = mock_notification_service.send.call_args[0][0]
        assert notification_data["type"] == "deliverable_workflow_failed"

    # TODO 4: Publish ProjectProgressUpdated event

    @pytest.mark.asyncio
    async def test_update_project_progress_publishes_event(self, saga):
        """Test that _update_project_progress publishes event."""
        mock_producer = Mock()
        mock_producer.publish = Mock()
        saga.event_producer = mock_producer

        result = await saga._update_project_progress(saga.context)

        assert "completion_percentage" in result
        mock_producer.publish.assert_called_once()
        call_args = mock_producer.publish.call_args[1]
        assert call_args["topic"] == "pm.projects"
        event = call_args["event"]
        assert event["type"] == "ProjectProgressUpdated"

    # TODO 5: Publish ProjectProgressRolledBack event

    @pytest.mark.asyncio
    async def test_rollback_project_progress_publishes_event(self, saga):
        """Test that _rollback_project_progress publishes event."""
        saga.context["update_project_progress"] = {"completion_percentage": 25}
        mock_producer = Mock()
        mock_producer.publish = Mock()
        saga.event_producer = mock_producer

        await saga._rollback_project_progress(saga.context)

        mock_producer.publish.assert_called_once()
        event = mock_producer.publish.call_args[1]["event"]
        assert event["type"] == "ProjectProgressRolledBack"

    # TODO 7: Index in Qdrant

    @pytest.mark.asyncio
    async def test_index_in_qdrant_indexes_deliverable(self, saga):
        """Test that _index_in_qdrant indexes deliverable content."""
        mock_qdrant = AsyncMock()
        mock_qdrant.upsert_point.return_value = None
        saga.qdrant_service = mock_qdrant

        mock_embedder = AsyncMock()
        mock_embedder.embed.return_value = [0.1] * 384
        saga.embedder_service = mock_embedder

        result = await saga._index_in_qdrant(saga.context)

        assert "vector_id" in result
        mock_embedder.embed.assert_called()
        mock_qdrant.upsert_point.assert_called_once()

    # TODO 8: Remove from Qdrant

    @pytest.mark.asyncio
    async def test_remove_from_index_deletes_from_qdrant(self, saga):
        """Test that _remove_from_index removes from Qdrant."""
        vector_id = f"vec_{uuid4().hex}"
        saga.context["index_in_qdrant"] = {"vector_id": vector_id}

        mock_qdrant = AsyncMock()
        mock_qdrant.delete_points.return_value = None
        saga.qdrant_service = mock_qdrant

        await saga._remove_from_index(saga.context)

        mock_qdrant.delete_points.assert_called_once()
        call_args = mock_qdrant.delete_points.call_args[1]
        assert call_args["collection_name"] == "deliverables"
        assert vector_id in call_args["point_ids"]

    # TODO 9: Send completion notification

    @pytest.mark.asyncio
    async def test_send_completion_notification_sends_notification(self, saga):
        """Test that _send_completion_notification sends notification."""
        mock_notification_service = AsyncMock()
        mock_notification_service.send.return_value = True
        saga.notification_service = mock_notification_service

        result = await saga._send_completion_notification(saga.context)

        assert "notification_id" in result
        mock_notification_service.send.assert_called_once()
        notification_data = mock_notification_service.send.call_args[0][0]
        assert notification_data["type"] == "deliverable_completed"

    @pytest.mark.asyncio
    async def test_saga_initialization_sets_dependencies(self):
        """Test that saga properly initializes with dependencies."""
        mock_producer = Mock()
        mock_notification_service = AsyncMock()
        mock_qdrant = AsyncMock()
        mock_embedder = AsyncMock()

        saga = DeliverableWorkflow(
            saga_id=f"saga_{uuid4().hex}",
            deliverable_id=f"del_{uuid4().hex}",
            project_id=f"prj_{uuid4().hex}",
            account_id=str(uuid4()),
            event_producer=mock_producer,
            notification_service=mock_notification_service,
            qdrant_service=mock_qdrant,
            embedder_service=mock_embedder,
        )

        assert saga.event_producer is mock_producer
        assert saga.notification_service is mock_notification_service
        assert saga.qdrant_service is mock_qdrant
        assert saga.embedder_service is mock_embedder
