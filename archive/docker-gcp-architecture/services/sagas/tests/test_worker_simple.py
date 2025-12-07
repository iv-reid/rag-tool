"""
Simplified tests for Saga Worker TODOs.
"""

import pytest
from unittest.mock import Mock, AsyncMock
from uuid import uuid4


class TestWorkerTodos:
    """Test worker TODO implementations."""

    @pytest.mark.asyncio
    async def test_worker_has_dlq_producer(self):
        """Test that worker accepts DLQ producer."""
        from services.sagas.worker import SagaWorker

        mock_dlq = AsyncMock()
        worker = SagaWorker(
            kafka_consumer=AsyncMock(),
            saga_repository=AsyncMock(),
            event_store=Mock(),
            dlq_producer=mock_dlq,
        )

        assert worker.dlq is mock_dlq

    @pytest.mark.asyncio
    async def test_worker_has_project_repository(self):
        """Test that worker accepts project repository."""
        from services.sagas.worker import SagaWorker

        mock_project_repo = AsyncMock()
        worker = SagaWorker(
            kafka_consumer=AsyncMock(),
            saga_repository=AsyncMock(),
            event_store=Mock(),
            project_repository=mock_project_repo,
        )

        assert worker.project_repository is mock_project_repo

    @pytest.mark.asyncio
    async def test_get_project_reviewers_calls_repository(self):
        """Test _get_project_reviewers fetches from repository."""
        from services.sagas.worker import SagaWorker

        mock_project_repo = AsyncMock()
        mock_project_repo.get_reviewers.return_value = ["rev1@example.com", "rev2@example.com"]

        worker = SagaWorker(
            kafka_consumer=AsyncMock(),
            saga_repository=AsyncMock(),
            event_store=Mock(),
            project_repository=mock_project_repo,
        )

        project_id = "prj_test"
        reviewers = await worker._get_project_reviewers(project_id)

        assert reviewers == ["rev1@example.com", "rev2@example.com"]
        mock_project_repo.get_reviewers.assert_called_once_with(project_id)

    @pytest.mark.asyncio
    async def test_get_project_reviewers_returns_default_on_error(self):
        """Test _get_project_reviewers returns default on error."""
        from services.sagas.worker import SagaWorker

        mock_project_repo = AsyncMock()
        mock_project_repo.get_reviewers.side_effect = Exception("DB error")

        worker = SagaWorker(
            kafka_consumer=AsyncMock(),
            saga_repository=AsyncMock(),
            event_store=Mock(),
            project_repository=mock_project_repo,
        )

        reviewers = await worker._get_project_reviewers("prj_test")

        assert reviewers == ["client@example.com"]

    @pytest.mark.asyncio
    async def test_get_project_reviewers_without_repository(self):
        """Test _get_project_reviewers without repository returns default."""
        from services.sagas.worker import SagaWorker

        worker = SagaWorker(
            kafka_consumer=AsyncMock(),
            saga_repository=AsyncMock(),
            event_store=Mock(),
            project_repository=None,
        )

        reviewers = await worker._get_project_reviewers("prj_test")

        assert reviewers == ["client@example.com"]
