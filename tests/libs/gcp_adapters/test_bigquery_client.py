"""
Unit tests for BigQueryReadClient adapter.

Tests BigQuery client functionality with mocked GCP clients.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from google.cloud.bigquery import ScalarQueryParameter

from libs.gcp_adapters.bigquery_client import BigQueryReadClient


class TestBigQueryReadClient:
    """Test BigQueryReadClient adapter."""

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    def test_initialization(self, mock_client_class, mock_gcp_project_id):
        """Test BigQueryReadClient initialization."""
        client = BigQueryReadClient(
            project_id=mock_gcp_project_id,
            dataset_id="test_dataset",
            location="US",
        )

        assert client.project_id == mock_gcp_project_id
        assert client.dataset_id == "test_dataset"
        assert client.location == "US"
        mock_client_class.assert_called_once()

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_pipeline(self, mock_client_class, mock_gcp_project_id):
        """Test fetch_pipeline query."""
        # Mock query results
        mock_row = {
            "account_id": "acc-123",
            "account_name": "Test Account",
            "stage": "qualified",
            "opportunity_count": 5,
            "total_value": 50000.0,
            "weighted_value": 12500.0,
            "avg_days_in_stage": 15.5,
        }

        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=[mock_row])
        mock_query_job.total_bytes_processed = 1024
        mock_query_job.total_bytes_billed = 1024

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        # Execute query
        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        results = await client.fetch_pipeline(
            account_id="acc-123", stage="qualified", page=1, page_size=50
        )

        # Verify
        assert len(results) == 1
        assert results[0]["account_id"] == "acc-123"
        assert results[0]["stage"] == "qualified"
        assert results[0]["opportunity_count"] == 5

        # Verify query was called
        mock_bq_client.query.assert_called_once()

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_pipeline_stages(self, mock_client_class, mock_gcp_project_id):
        """Test fetch_pipeline_stages aggregation."""
        mock_rows = [
            {
                "stage": "lead",
                "total_opportunities": 10,
                "total_value": 100000.0,
                "weighted_value": 10000.0,
            },
            {
                "stage": "qualified",
                "total_opportunities": 5,
                "total_value": 50000.0,
                "weighted_value": 12500.0,
            },
        ]

        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=mock_rows)
        mock_query_job.total_bytes_processed = 2048
        mock_query_job.total_bytes_billed = 2048

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        results = await client.fetch_pipeline_stages(account_id="acc-123")

        assert len(results) == 2
        assert results[0]["stage"] == "lead"
        assert results[1]["stage"] == "qualified"

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_project_health(self, mock_client_class, mock_gcp_project_id):
        """Test fetch_project_health query."""
        mock_row = {
            "project_id": "proj-123",
            "project_name": "Test Project",
            "account_id": "acc-123",
            "status": "active",
            "health_score": 85,
            "budget_utilization": 65.5,
            "schedule_variance": 0.0,
            "risk_count": 0,
            "overdue_tasks": 2,
            "milestone_completion_rate": 75.0,
        }

        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=[mock_row])
        mock_query_job.total_bytes_processed = 512
        mock_query_job.total_bytes_billed = 512

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        result = await client.fetch_project_health(project_id="proj-123")

        assert result is not None
        assert result["project_id"] == "proj-123"
        assert result["health_score"] == 85
        assert result["overdue_tasks"] == 2

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_project_health_not_found(
        self, mock_client_class, mock_gcp_project_id
    ):
        """Test fetch_project_health when project not found."""
        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=[])  # No results
        mock_query_job.total_bytes_processed = 256
        mock_query_job.total_bytes_billed = 256

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        result = await client.fetch_project_health(project_id="nonexistent")

        assert result is None

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_projects(self, mock_client_class, mock_gcp_project_id):
        """Test fetch_projects with filters."""
        mock_rows = [
            {
                "project_id": "proj-1",
                "project_name": "Project 1",
                "account_id": "acc-123",
                "status": "active",
                "health_score": 90,
            },
            {
                "project_id": "proj-2",
                "project_name": "Project 2",
                "account_id": "acc-123",
                "status": "active",
                "health_score": 75,
            },
        ]

        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=mock_rows)
        mock_query_job.total_bytes_processed = 1024
        mock_query_job.total_bytes_billed = 1024

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        results = await client.fetch_projects(
            account_id="acc-123", status="active", page=1, page_size=50
        )

        assert len(results) == 2
        assert results[0]["project_id"] == "proj-1"
        assert results[1]["project_id"] == "proj-2"

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_ar_aging(self, mock_client_class, mock_gcp_project_id):
        """Test fetch_ar_aging report."""
        mock_row = {
            "current_0_30": 10000.0,
            "days_31_60": 5000.0,
            "days_61_90": 2000.0,
            "days_over_90": 1000.0,
            "total_ar": 18000.0,
            "total_accounts": 5,
        }

        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=[mock_row])
        mock_query_job.total_bytes_processed = 512
        mock_query_job.total_bytes_billed = 512

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        result = await client.fetch_ar_aging(account_id="acc-123")

        assert result["total_ar"] == 18000.0
        assert result["current_0_30"] == 10000.0
        assert result["days_over_90"] == 1000.0

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_client_portal_data(
        self, mock_client_class, mock_gcp_project_id
    ):
        """Test fetch_client_portal_data query."""
        mock_row = {
            "account_id": "acc-123",
            "account_name": "Test Account",
            "active_projects": 3,
            "pending_deliverables": 5,
            "overdue_invoices": 1,
            "total_ar": 5000.0,
            "primary_contact_name": "John Doe",
            "primary_contact_email": "john@example.com",
        }

        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=[mock_row])
        mock_query_job.total_bytes_processed = 256
        mock_query_job.total_bytes_billed = 256

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        result = await client.fetch_client_portal_data(client_id="acc-123")

        assert result is not None
        assert result["account_id"] == "acc-123"
        assert result["active_projects"] == 3
        assert result["primary_contact_email"] == "john@example.com"

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_fetch_client_projects(self, mock_client_class, mock_gcp_project_id):
        """Test fetch_client_projects query."""
        mock_rows = [
            {
                "project_id": "proj-1",
                "project_name": "Project 1",
                "status": "active",
                "health_score": 90,
                "milestone_completion_rate": 80.0,
            },
            {
                "project_id": "proj-2",
                "project_name": "Project 2",
                "status": "active",
                "health_score": 75,
                "milestone_completion_rate": 60.0,
            },
        ]

        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=mock_rows)
        mock_query_job.total_bytes_processed = 512
        mock_query_job.total_bytes_billed = 512

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        results = await client.fetch_client_projects(client_id="acc-123")

        assert len(results) == 2
        assert results[0]["project_id"] == "proj-1"
        assert results[1]["project_id"] == "proj-2"

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_health_check_success(self, mock_client_class, mock_gcp_project_id):
        """Test health_check returns True when connection is healthy."""
        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=[{"health": 1}])

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        is_healthy = await client.health_check()

        assert is_healthy is True

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_health_check_failure(self, mock_client_class, mock_gcp_project_id):
        """Test health_check returns False on error."""
        mock_bq_client = Mock()
        mock_bq_client.query = Mock(side_effect=Exception("Connection failed"))
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        is_healthy = await client.health_check()

        assert is_healthy is False

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    def test_close(self, mock_client_class, mock_gcp_project_id):
        """Test client close."""
        mock_bq_client = Mock()
        mock_bq_client.close = Mock()
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        client.close()

        mock_bq_client.close.assert_called_once()

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    def test_context_manager(self, mock_client_class, mock_gcp_project_id):
        """Test context manager support."""
        mock_bq_client = Mock()
        mock_bq_client.close = Mock()
        mock_client_class.return_value = mock_bq_client

        with BigQueryReadClient(project_id=mock_gcp_project_id) as client:
            assert client.project_id == mock_gcp_project_id

        mock_bq_client.close.assert_called_once()

    def test_initialization_without_project_id(self, monkeypatch):
        """Test initialization fails without project ID."""
        monkeypatch.delenv("GCP_PROJECT_ID", raising=False)

        with pytest.raises(ValueError, match="GCP_PROJECT_ID must be set"):
            BigQueryReadClient(project_id=None)

    @patch("libs.gcp_adapters.bigquery_client.bigquery.Client")
    async def test_pagination(self, mock_client_class, mock_gcp_project_id):
        """Test pagination works correctly."""
        # Page 2, size 10 should offset by 10
        mock_query_job = Mock()
        mock_query_job.result = Mock(return_value=[])
        mock_query_job.total_bytes_processed = 128
        mock_query_job.total_bytes_billed = 128

        mock_bq_client = Mock()
        mock_bq_client.query = Mock(return_value=mock_query_job)
        mock_client_class.return_value = mock_bq_client

        client = BigQueryReadClient(project_id=mock_gcp_project_id)
        await client.fetch_pipeline(page=2, page_size=10)

        # Verify offset calculation (page 2, size 10 = offset 10)
        call_args = mock_bq_client.query.call_args

        # Get the job_config parameter
        job_config = call_args[1]["job_config"]
        parameters = job_config.query_parameters

        # Check that parameters include correct offset
        limit_param = next(p for p in parameters if p.name == "limit")
        offset_param = next(p for p in parameters if p.name == "offset")

        assert limit_param.value == 10
        assert offset_param.value == 10  # (page-1) * page_size = (2-1) * 10
