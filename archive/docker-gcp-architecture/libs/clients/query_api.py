"""
Query API Client

Client for the Agency OS Query API (read operations).
"""

from typing import Any, Dict, List, Optional

from libs.clients.base import BaseClient, ClientConfig


class QueryAPIClient(BaseClient):
    """
    Client for Query API operations.

    Example:
        client = QueryAPIClient(ClientConfig(base_url="http://localhost:8001"))
        pipeline = await client.get_pipeline(stage="Proposal")
        health = await client.get_project_health(project_id="proj_123")
    """

    def __init__(self, config: ClientConfig) -> None:
        super().__init__(config)

    # Pipeline Views
    async def get_pipeline(
        self,
        account_id: Optional[str] = None,
        stage: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get sales pipeline"""
        params = {"limit": limit, "offset": offset}
        if account_id:
            params["account_id"] = account_id
        if stage:
            params["stage"] = stage
        if status:
            params["status"] = status

        response = await self.get("/pipeline", params=params, correlation_id=correlation_id)
        return response.get("items", [])

    # Project Views
    async def get_project_health(
        self,
        project_id: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get project health metrics"""
        return await self.get(f"/projects/{project_id}/health", correlation_id=correlation_id)

    async def get_projects(
        self,
        client_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get projects"""
        params = {"limit": limit, "offset": offset}
        if client_id:
            params["client_id"] = client_id
        if status:
            params["status"] = status

        response = await self.get("/projects", params=params, correlation_id=correlation_id)
        return response.get("items", [])

    # Finance Views
    async def get_ar_aging(
        self,
        account_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get AR aging report"""
        params = {}
        if account_id:
            params["account_id"] = account_id

        return await self.get("/ar-aging", params=params, correlation_id=correlation_id)

    async def get_invoices(
        self,
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get invoices"""
        params = {"limit": limit, "offset": offset}
        if project_id:
            params["project_id"] = project_id
        if status:
            params["status"] = status

        response = await self.get("/invoices", params=params, correlation_id=correlation_id)
        return response.get("items", [])

    # Client Portal Views
    async def get_client_portal_data(
        self,
        client_id: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get client portal dashboard data"""
        return await self.get(f"/clients/{client_id}/portal", correlation_id=correlation_id)

    async def get_client_projects(
        self,
        client_id: str,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get client projects"""
        response = await self.get(f"/clients/{client_id}/projects", correlation_id=correlation_id)
        return response.get("items", [])

    async def get_client_deliverables(
        self,
        client_id: str,
        limit: int = 50,
        offset: int = 0,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get client deliverables"""
        params = {"limit": limit, "offset": offset}
        response = await self.get(
            f"/clients/{client_id}/deliverables",
            params=params,
            correlation_id=correlation_id,
        )
        return response.get("items", [])

    async def get_client_invoices(
        self,
        client_id: str,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get client invoices"""
        params = {"limit": limit, "offset": offset}
        if status:
            params["status"] = status

        response = await self.get(
            f"/clients/{client_id}/invoices",
            params=params,
            correlation_id=correlation_id,
        )
        return response.get("items", [])
