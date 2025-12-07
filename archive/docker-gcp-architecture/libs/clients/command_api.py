"""
Command API Client

Client for the Agency OS Command API (write operations).
"""

from typing import Any, Dict, Optional

from libs.clients.base import BaseClient, ClientConfig


class CommandAPIClient(BaseClient):
    """
    Client for Command API operations.

    Example:
        client = CommandAPIClient(ClientConfig(base_url="http://localhost:8000"))
        account = await client.create_account(name="Acme Corp", industry="Software")
        opportunity = await client.create_opportunity(account_id=account["id"], ...)
    """

    def __init__(self, config: ClientConfig) -> None:
        super().__init__(config)

    # CRM Operations
    async def create_account(
        self,
        name: str,
        industry: str,
        website: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create new account"""
        return await self.post(
            "/accounts",
            json={"name": name, "industry": industry, "website": website},
            correlation_id=correlation_id,
        )

    async def create_opportunity(
        self,
        account_id: str,
        name: str,
        amount: float,
        stage: str = "Prospecting",
        probability: int = 10,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create new opportunity"""
        return await self.post(
            "/opportunities",
            json={
                "account_id": account_id,
                "name": name,
                "amount": amount,
                "stage": stage,
                "probability": probability,
            },
            correlation_id=correlation_id,
        )

    async def advance_opportunity_stage(
        self,
        opportunity_id: str,
        new_stage: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Advance opportunity to new stage"""
        return await self.post(
            f"/opportunities/{opportunity_id}/advance-stage",
            json={"new_stage": new_stage},
            correlation_id=correlation_id,
        )

    # Proposal Operations
    async def draft_proposal(
        self,
        opportunity_id: str,
        title: str,
        content: str,
        pricing: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Draft new proposal"""
        return await self.post(
            "/proposals",
            json={
                "opportunity_id": opportunity_id,
                "title": title,
                "content": content,
                "pricing": pricing,
            },
            correlation_id=correlation_id,
        )

    async def share_proposal(
        self,
        proposal_id: str,
        recipient_email: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Share proposal with client"""
        return await self.post(
            f"/proposals/{proposal_id}/share",
            json={"recipient_email": recipient_email},
            correlation_id=correlation_id,
        )

    async def sign_proposal(
        self,
        proposal_id: str,
        signer_name: str,
        signature: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sign proposal"""
        return await self.post(
            f"/proposals/{proposal_id}/sign",
            json={"signer_name": signer_name, "signature": signature},
            correlation_id=correlation_id,
        )

    # Project Operations
    async def start_project(
        self,
        opportunity_id: str,
        name: str,
        start_date: str,
        end_date: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Start new project"""
        return await self.post(
            "/projects",
            json={
                "opportunity_id": opportunity_id,
                "name": name,
                "start_date": start_date,
                "end_date": end_date,
            },
            correlation_id=correlation_id,
        )

    async def submit_deliverable(
        self,
        project_id: str,
        milestone_id: str,
        title: str,
        artifact_uri: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Submit deliverable"""
        return await self.post(
            "/deliverables",
            json={
                "project_id": project_id,
                "milestone_id": milestone_id,
                "title": title,
                "artifact_uri": artifact_uri,
            },
            correlation_id=correlation_id,
        )

    async def approve_deliverable(
        self,
        deliverable_id: str,
        comment: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Approve deliverable"""
        return await self.post(
            f"/deliverables/{deliverable_id}/approve",
            json={"comment": comment},
            correlation_id=correlation_id,
        )

    # Finance Operations
    async def issue_invoice(
        self,
        project_id: str,
        invoice_type: str,
        amount: float,
        due_date: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Issue invoice"""
        return await self.post(
            "/invoices",
            json={
                "project_id": project_id,
                "invoice_type": invoice_type,
                "amount": amount,
                "due_date": due_date,
            },
            correlation_id=correlation_id,
        )

    async def record_payment(
        self,
        invoice_id: str,
        amount: float,
        payment_method: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record payment"""
        return await self.post(
            f"/invoices/{invoice_id}/payments",
            json={"amount": amount, "payment_method": payment_method},
            correlation_id=correlation_id,
        )
