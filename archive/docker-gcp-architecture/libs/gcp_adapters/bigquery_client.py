"""
Google BigQuery Client for Read API.

Replaces Materialize with BigQuery for CQRS read side.
Provides query interface for materialized views stored in BigQuery.
"""
import logging
import os
from typing import Any, Optional
from datetime import datetime

from google.cloud import bigquery
from google.cloud.bigquery import QueryJobConfig, ScalarQueryParameter
from google.api_core import retry

logger = logging.getLogger(__name__)


class BigQueryReadClient:
    """
    BigQuery client for reading materialized views.

    Replaces direct Materialize SQL queries with BigQuery queries.
    Maintains same query patterns and response formats.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        dataset_id: str = "agency_os",
        location: str = "US",
    ):
        """
        Initialize BigQuery client.

        Args:
            project_id: GCP project ID (defaults to env var GCP_PROJECT_ID)
            dataset_id: BigQuery dataset name
            location: BigQuery location (e.g., "US", "us-central1")
        """
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        if not self.project_id:
            raise ValueError("GCP_PROJECT_ID must be set")

        self.dataset_id = dataset_id
        self.location = location

        # Initialize client
        self.client = bigquery.Client(project=self.project_id, location=location)

        # Verify dataset exists
        try:
            dataset_ref = f"{self.project_id}.{self.dataset_id}"
            self.client.get_dataset(dataset_ref)
            logger.info(f"Verified dataset exists: {dataset_ref}")
        except Exception as e:
            logger.error(f"Dataset '{dataset_ref}' does not exist: {e}")
            raise ValueError(f"BigQuery dataset '{dataset_ref}' must be created before starting service")

        logger.info(
            "BigQueryReadClient initialized",
            extra={
                "project_id": self.project_id,
                "dataset": dataset_id,
                "location": location,
            },
        )

    def _table_ref(self, table_name: str) -> str:
        """Get fully-qualified table reference."""
        return f"{self.project_id}.{self.dataset_id}.{table_name}"

    @retry.Retry(predicate=retry.if_transient_error, deadline=60.0)
    def _execute_query(
        self,
        query: str,
        parameters: Optional[list[ScalarQueryParameter]] = None,
    ) -> list[dict[str, Any]]:
        """
        Execute BigQuery query and return results as list of dicts.

        Args:
            query: SQL query string
            parameters: Optional query parameters

        Returns:
            List of dictionaries (one per row)
        """
        job_config = QueryJobConfig()
        job_config.use_query_cache = True  # Use cached results for 24 hours
        if parameters:
            job_config.query_parameters = parameters

        # Add timeout
        job_config.job_timeout_ms = 60000  # 60 seconds

        try:
            query_job = self.client.query(query, job_config=job_config, timeout=60.0)
            results = query_job.result()  # Wait for query to complete

            # Convert to list of dicts
            rows = [dict(row) for row in results]

            logger.debug(
                "BigQuery query executed",
                extra={
                    "query_hash": hash(query),
                    "rows_returned": len(rows),
                    "bytes_processed": query_job.total_bytes_processed,
                    "bytes_billed": query_job.total_bytes_billed,
                },
            )

            return rows

        except Exception as e:
            logger.error(
                "BigQuery query failed",
                extra={
                    "query": query[:200],  # Log first 200 chars
                    "error": str(e),
                },
                exc_info=True,
            )
            raise

    def fetch_pipeline(
        self,
        account_id: Optional[str] = None,
        stage: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> list[dict[str, Any]]:
        """
        Fetch pipeline data from mv_pipeline view.

        Args:
            account_id: Filter by account ID
            stage: Filter by opportunity stage
            page: Page number (1-indexed)
            page_size: Results per page

        Returns:
            List of pipeline records
        """
        table_ref = self._table_ref("mv_pipeline")
        offset = (page - 1) * page_size

        query = f"""
            SELECT
                account_id,
                account_name,
                stage,
                opportunity_count,
                total_value,
                weighted_value,
                avg_days_in_stage,
                last_updated
            FROM `{table_ref}`
            WHERE (@account_id IS NULL OR account_id = @account_id)
              AND (@stage IS NULL OR stage = @stage)
            ORDER BY last_updated DESC
            LIMIT @limit OFFSET @offset
        """

        parameters = [
            ScalarQueryParameter("account_id", "STRING", account_id),
            ScalarQueryParameter("stage", "STRING", stage),
            ScalarQueryParameter("limit", "INT64", page_size),
            ScalarQueryParameter("offset", "INT64", offset),
        ]

        return self._execute_query(query, parameters)

    def fetch_pipeline_stages(
        self,
        account_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        Fetch aggregated pipeline data by stage.

        Args:
            account_id: Optional account filter

        Returns:
            List of stage summaries
        """
        table_ref = self._table_ref("mv_pipeline")

        query = f"""
            SELECT
                stage,
                SUM(opportunity_count) as total_opportunities,
                SUM(total_value) as total_value,
                SUM(weighted_value) as weighted_value,
                AVG(avg_days_in_stage) as avg_days_in_stage
            FROM `{table_ref}`
            WHERE (@account_id IS NULL OR account_id = @account_id)
            GROUP BY stage
            ORDER BY
                CASE stage
                    WHEN 'lead' THEN 1
                    WHEN 'qualified' THEN 2
                    WHEN 'proposal' THEN 3
                    WHEN 'negotiation' THEN 4
                    WHEN 'closed_won' THEN 5
                    WHEN 'closed_lost' THEN 6
                    ELSE 7
                END
        """

        parameters = [
            ScalarQueryParameter("account_id", "STRING", account_id),
        ]

        return self._execute_query(query, parameters)

    def fetch_project_health(
        self,
        project_id: str,
    ) -> Optional[dict[str, Any]]:
        """
        Fetch project health data for a specific project.

        Args:
            project_id: Project ID

        Returns:
            Project health record or None if not found
        """
        table_ref = self._table_ref("mv_project_health")

        query = f"""
            SELECT
                project_id,
                project_name,
                account_id,
                status,
                health_score,
                budget_utilization,
                schedule_variance,
                risk_count,
                overdue_tasks,
                milestone_completion_rate,
                last_updated
            FROM `{table_ref}`
            WHERE project_id = @project_id
            LIMIT 1
        """

        parameters = [
            ScalarQueryParameter("project_id", "STRING", project_id),
        ]

        results = self._execute_query(query, parameters)
        return results[0] if results else None

    def fetch_projects(
        self,
        account_id: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> list[dict[str, Any]]:
        """
        Fetch list of projects with optional filters.

        Args:
            account_id: Filter by account ID
            status: Filter by project status
            page: Page number
            page_size: Results per page

        Returns:
            List of project records
        """
        table_ref = self._table_ref("mv_project_health")
        offset = (page - 1) * page_size

        query = f"""
            SELECT
                project_id,
                project_name,
                account_id,
                status,
                health_score,
                budget_utilization,
                schedule_variance,
                risk_count,
                last_updated
            FROM `{table_ref}`
            WHERE (@account_id IS NULL OR account_id = @account_id)
              AND (@status IS NULL OR status = @status)
            ORDER BY last_updated DESC
            LIMIT @limit OFFSET @offset
        """

        parameters = [
            ScalarQueryParameter("account_id", "STRING", account_id),
            ScalarQueryParameter("status", "STRING", status),
            ScalarQueryParameter("limit", "INT64", page_size),
            ScalarQueryParameter("offset", "INT64", offset),
        ]

        return self._execute_query(query, parameters)

    def fetch_ar_aging(
        self,
        account_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Fetch AR aging report.

        Args:
            account_id: Optional account filter

        Returns:
            AR aging summary with buckets
        """
        table_ref = self._table_ref("mv_ar_aging")

        query = f"""
            SELECT
                SUM(current_0_30) as current_0_30,
                SUM(days_31_60) as days_31_60,
                SUM(days_61_90) as days_61_90,
                SUM(days_over_90) as days_over_90,
                SUM(total_ar) as total_ar,
                COUNT(DISTINCT account_id) as total_accounts
            FROM `{table_ref}`
            WHERE (@account_id IS NULL OR account_id = @account_id)
        """

        parameters = [
            ScalarQueryParameter("account_id", "STRING", account_id),
        ]

        results = self._execute_query(query, parameters)
        return results[0] if results else {}

    def fetch_client_portal_data(
        self,
        client_id: str,
    ) -> Optional[dict[str, Any]]:
        """
        Fetch client portal data for a specific client.

        Args:
            client_id: Client/Account ID

        Returns:
            Client portal data or None
        """
        table_ref = self._table_ref("mv_client_portal")

        query = f"""
            SELECT
                account_id,
                account_name,
                active_projects,
                pending_deliverables,
                overdue_invoices,
                total_ar,
                last_activity,
                primary_contact_name,
                primary_contact_email
            FROM `{table_ref}`
            WHERE account_id = @client_id
            LIMIT 1
        """

        parameters = [
            ScalarQueryParameter("client_id", "STRING", client_id),
        ]

        results = self._execute_query(query, parameters)
        return results[0] if results else None

    def fetch_client_projects(
        self,
        client_id: str,
    ) -> list[dict[str, Any]]:
        """
        Fetch all projects for a specific client.

        Args:
            client_id: Client/Account ID

        Returns:
            List of project records
        """
        table_ref = self._table_ref("mv_project_health")

        query = f"""
            SELECT
                project_id,
                project_name,
                status,
                health_score,
                milestone_completion_rate,
                last_updated
            FROM `{table_ref}`
            WHERE account_id = @client_id
            ORDER BY last_updated DESC
        """

        parameters = [
            ScalarQueryParameter("client_id", "STRING", client_id),
        ]

        return self._execute_query(query, parameters)

    def close(self):
        """Close BigQuery client."""
        self.client.close()
        logger.info("BigQueryReadClient closed")

    def health_check(self) -> bool:
        """
        Check if BigQuery connection is healthy.

        Returns:
            True if connection is healthy
        """
        try:
            # Simple query to test connection
            query = "SELECT 1 as health"
            results = self._execute_query(query)
            return len(results) == 1 and results[0]["health"] == 1
        except Exception as e:
            logger.error(f"BigQuery health check failed: {e}")
            return False

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
