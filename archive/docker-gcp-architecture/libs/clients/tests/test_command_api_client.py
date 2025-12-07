"""Tests for libs.clients.command_api.CommandAPIClient."""

import pytest

from libs.clients.base import ClientConfig
from libs.clients.command_api import CommandAPIClient


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method_name,kwargs,expected_path,expected_payload",
    [
        (
            "create_account",
            {
                "name": "Acme",
                "industry": "Software",
                "website": "acme.com",
                "correlation_id": "corr",
            },
            "/accounts",
            {"name": "Acme", "industry": "Software", "website": "acme.com"},
        ),
        (
            "create_opportunity",
            {
                "account_id": "acc-1",
                "name": "Website",
                "amount": 50000.0,
                "stage": "Proposal",
                "probability": 70,
                "correlation_id": "corr",
            },
            "/opportunities",
            {
                "account_id": "acc-1",
                "name": "Website",
                "amount": 50000.0,
                "stage": "Proposal",
                "probability": 70,
            },
        ),
        (
            "advance_opportunity_stage",
            {
                "opportunity_id": "opp-1",
                "new_stage": "Negotiation",
                "correlation_id": "cid",
            },
            "/opportunities/opp-1/advance-stage",
            {"new_stage": "Negotiation"},
        ),
        (
            "draft_proposal",
            {
                "opportunity_id": "opp-1",
                "title": "Proposal",
                "content": "Body",
                "pricing": {"subtotal": 10_000},
                "correlation_id": "123",
            },
            "/proposals",
            {
                "opportunity_id": "opp-1",
                "title": "Proposal",
                "content": "Body",
                "pricing": {"subtotal": 10_000},
            },
        ),
        (
            "share_proposal",
            {
                "proposal_id": "prop-1",
                "recipient_email": "client@example.com",
            },
            "/proposals/prop-1/share",
            {"recipient_email": "client@example.com"},
        ),
        (
            "sign_proposal",
            {
                "proposal_id": "prop-1",
                "signer_name": "Jane",
                "signature": "signature-data",
            },
            "/proposals/prop-1/sign",
            {"signer_name": "Jane", "signature": "signature-data"},
        ),
        (
            "start_project",
            {
                "opportunity_id": "opp-2",
                "name": "Project",
                "start_date": "2025-01-01",
                "end_date": "2025-03-31",
            },
            "/projects",
            {
                "opportunity_id": "opp-2",
                "name": "Project",
                "start_date": "2025-01-01",
                "end_date": "2025-03-31",
            },
        ),
        (
            "submit_deliverable",
            {
                "project_id": "proj-1",
                "milestone_id": "milestone-1",
                "title": "Mockups",
                "artifact_uri": "s3://bucket/mockups.pdf",
            },
            "/deliverables",
            {
                "project_id": "proj-1",
                "milestone_id": "milestone-1",
                "title": "Mockups",
                "artifact_uri": "s3://bucket/mockups.pdf",
            },
        ),
        (
            "approve_deliverable",
            {
                "deliverable_id": "deliv-1",
                "comment": "Looks good",
            },
            "/deliverables/deliv-1/approve",
            {"comment": "Looks good"},
        ),
        (
            "issue_invoice",
            {
                "project_id": "proj-1",
                "invoice_type": "Deposit",
                "amount": 15000.0,
                "due_date": "2025-02-01",
            },
            "/invoices",
            {
                "project_id": "proj-1",
                "invoice_type": "Deposit",
                "amount": 15000.0,
                "due_date": "2025-02-01",
            },
        ),
        (
            "record_payment",
            {
                "invoice_id": "inv-1",
                "amount": 7500.0,
                "payment_method": "credit_card",
            },
            "/invoices/inv-1/payments",
            {"amount": 7500.0, "payment_method": "credit_card"},
        ),
    ],
)
async def test_command_api_methods_delegate_to_post(
    method_name, kwargs, expected_path, expected_payload
):
    client = CommandAPIClient(ClientConfig(base_url="https://api.example"))
    calls = {"count": 0}

    async def fake_post(path, json=None, correlation_id=None):
        calls["count"] += 1
        calls["path"] = path
        calls["json"] = json
        calls["correlation_id"] = correlation_id
        return {"status": "ok"}

    client.post = fake_post

    result = await getattr(client, method_name)(**kwargs)

    assert result == {"status": "ok"}
    assert calls["count"] == 1
    assert calls["path"] == expected_path
    assert calls["json"] == expected_payload
    if "correlation_id" in kwargs:
        assert calls["correlation_id"] == kwargs["correlation_id"]
