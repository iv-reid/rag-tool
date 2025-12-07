"""
Tests for Saga Worker.

Testing all TODO implementations using TDD methodology.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from uuid import uuid4


class TestSagaWorkerTodos:
    """Test all TODO implementations in worker.py"""

    @pytest.fixture
    def mock_dependencies(self):
        """Create mock dependencies."""
        mock_consumer = AsyncMock()
        mock_repo = AsyncMock()
        mock_event_store = Mock()
        mock_dlq = AsyncMock()
        mock_project_repo = AsyncMock()

        return {
            "consumer": mock_consumer,
            "repo": mock_repo,
            "event_store": mock_event_store,
            "dlq": mock_dlq,
            "project_repo": mock_project_repo,
        }

    @pytest.fixture
    def worker(self, mock_dependencies):
        """Create worker instance."""
        from services.sagas.worker import SagaWorker

        return SagaWorker(
            kafka_consumer=mock_dependencies["consumer"],
            saga_repository=mock_dependencies["repo"],
            event_store=mock_dependencies["event_store"],
            dlq_producer=mock_dependencies["dlq"],
            project_repository=mock_dependencies["project_repo"],
        )

    # TODO 1: Send to DLQ

    @pytest.mark.asyncio
    async def test_handle_event_sends_to_dlq_on_error(self, worker, mock_dependencies):
        """Test that failed events are sent to DLQ."""
        event = {
            "event_id": str(uuid4()),
            "type": "InvalidEvent",
            "data": {},
        }

        # Simulate error handling by triggering unknown event type
        # The _handle_event method should catch exceptions and send to DLQ
        with patch.object(worker, "_handle_proposal_signed", side_effect=Exception("Test error")):
            event["type"] = "ProposalSigned"
            await worker._handle_event(event)

        # DLQ should have been called
        mock_dependencies["dlq"].send.assert_called_once()
        call_args = mock_dependencies["dlq"].send.call_args[0]
        assert call_args[0] == event
        assert "error" in call_args[1]

    # TODO 2: Fetch reviewers from project

    @pytest.mark.asyncio
    async def test_handle_deliverable_submitted_fetches_reviewers(self, worker, mock_dependencies):
        """Test that deliverable submission fetches reviewers from project."""
        project_id = f"prj_{uuid4().hex}"
        deliverable_id = f"del_{uuid4().hex}"

        event = {
            "event_id": str(uuid4()),
            "type": "DeliverableSubmitted",
            "aggregate": {"id": deliverable_id},
            "data": {
                "project_id": project_id,
                "title": "Test Deliverable",
            },
            "meta": {"account_id": str(uuid4())},
        }

        # Mock project repository to return reviewers
        mock_dependencies["project_repo"].get_reviewers.return_value = [
            "reviewer1@example.com",
            "reviewer2@example.com",
        ]

        await worker._handle_deliverable_submitted(event)

        # Should have fetched reviewers from project
        mock_dependencies["project_repo"].get_reviewers.assert_called_once_with(project_id)

        # Should have saved saga with reviewers in context
        save_call = mock_dependencies["repo"].save.call_args_list[0][0][0]
        assert "reviewers" in save_call.context
        assert len(save_call.context["reviewers"]) == 2

    # TODO 3: Initialize dependencies

    @pytest.mark.asyncio
    async def test_main_initializes_dependencies(self):
        """Test that main function initializes all required dependencies."""
        # The main function now has all dependencies initialized
        # We'll verify by checking the structure is correct
        from services.sagas.worker import main

        # Mock environment and components
        with patch.dict("os.environ", {"KAFKA_BOOTSTRAP_SERVERS": "localhost:9092"}):
            with patch("services.sagas.worker.KafkaEventConsumer") as mock_consumer_class:
                with patch("services.sagas.worker.SagaRepository") as mock_repo_class:
                    with patch("services.sagas.worker.EventProducer") as mock_producer_class:
                        with patch("services.sagas.worker.QdrantService") as mock_qdrant_class:
                            with patch("services.sagas.worker.SagaWorker") as mock_worker_class:
                                # Mock instances
                                mock_worker = AsyncMock()
                                mock_worker_class.return_value = mock_worker
                                mock_worker.start.side_effect = KeyboardInterrupt()  # Exit immediately

                                # Run main - it should initialize all dependencies
                                await main()

                                # Verify components were created
                                mock_consumer_class.assert_called_once()
                                mock_repo_class.assert_called_once()
                                mock_producer_class.assert_called_once()
                                mock_qdrant_class.assert_called_once()
                                mock_worker_class.assert_called_once()
                                mock_worker.stop.assert_called_once()

    @pytest.mark.asyncio
    async def test_worker_initialization_with_all_dependencies(self):
        """Test worker accepts all required dependencies."""
        from services.sagas.worker import SagaWorker

        mock_consumer = AsyncMock()
        mock_repo = AsyncMock()
        mock_event_store = Mock()
        mock_dlq = AsyncMock()
        mock_project_repo = AsyncMock()

        worker = SagaWorker(
            kafka_consumer=mock_consumer,
            saga_repository=mock_repo,
            event_store=mock_event_store,
            dlq_producer=mock_dlq,
            project_repository=mock_project_repo,
        )

        assert worker.consumer is mock_consumer
        assert worker.saga_repo is mock_repo
        assert worker.event_store is mock_event_store
        assert worker.dlq is mock_dlq
        assert worker.project_repository is mock_project_repo
