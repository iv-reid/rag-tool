"""Tests for libs.clients.query_api.QueryAPIClient."""

import pytest

from libs.clients.base import ClientConfig
from libs.clients.query_api import QueryAPIClient


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method_name,kwargs,expected_path,expected_params,response_payload,expected_result",
    [
        (
            "get_pipeline",
            {
                "account_id": "acc-1",
                "stage": "Proposal",
                "status": "Open",
                "limit": 50,
                "offset": 10,
                "correlation_id": "corr",
            },
            "/pipeline",
            {
                "limit": 50,
                "offset": 10,
                "account_id": "acc-1",
                "stage": "Proposal",
                "status": "Open",
            },
            {"items": [{"id": "opp-1"}]},
            [{"id": "opp-1"}],
        ),
        (
            "get_project_health",
            {"project_id": "proj-1"},
            "/projects/proj-1/health",
            None,
            {"status": "green"},
            {"status": "green"},
        ),
        (
            "get_projects",
            {"client_id": "client-1", "status": "Active", "limit": 25, "offset": 5},
            "/projects",
            {
                "limit": 25,
                "offset": 5,
                "client_id": "client-1",
                "status": "Active",
            },
            {"items": [{"id": "proj-1"}]},
            [{"id": "proj-1"}],
        ),
        (
            "get_ar_aging",
            {"account_id": "acc-1"},
            "/ar-aging",
            {"account_id": "acc-1"},
            {"buckets": []},
            {"buckets": []},
        ),
        (
            "get_invoices",
            {
                "project_id": "proj-1",
                "status": "Open",
                "limit": 20,
                "offset": 0,
            },
            "/invoices",
            {
                "limit": 20,
                "offset": 0,
                "project_id": "proj-1",
                "status": "Open",
            },
            {"items": [{"id": "inv-1"}]},
            [{"id": "inv-1"}],
        ),
        (
            "get_client_portal_data",
            {"client_id": "client-9"},
            "/clients/client-9/portal",
            None,
            {"projects": []},
            {"projects": []},
        ),
        (
            "get_client_projects",
            {"client_id": "client-9"},
            "/clients/client-9/projects",
            None,
            {"items": [{"id": "proj-1"}]},
            [{"id": "proj-1"}],
        ),
        (
            "get_client_deliverables",
            {"client_id": "client-9", "limit": 10, "offset": 2},
            "/clients/client-9/deliverables",
            {"limit": 10, "offset": 2},
            {"items": [{"id": "deliv-1"}]},
            [{"id": "deliv-1"}],
        ),
        (
            "get_client_invoices",
            {"client_id": "client-9", "status": "Paid", "limit": 10, "offset": 0},
            "/clients/client-9/invoices",
            {
                "limit": 10,
                "offset": 0,
                "status": "Paid",
            },
            {"items": [{"id": "inv-2"}]},
            [{"id": "inv-2"}],
        ),
    ],
)
async def test_query_api_methods_delegate_to_get(
    method_name,
    kwargs,
    expected_path,
    expected_params,
    response_payload,
    expected_result,
):
    client = QueryAPIClient(ClientConfig(base_url="https://api.example"))
    calls = {}

    async def fake_get(path, params=None, correlation_id=None):
        calls["path"] = path
        calls["params"] = params
        calls["correlation_id"] = correlation_id
        return response_payload

    client.get = fake_get

    result = await getattr(client, method_name)(**kwargs)

    assert result == expected_result
    assert calls["path"] == expected_path
    if expected_params is None:
        assert calls["params"] in (None, {})
    else:
        assert calls["params"] == expected_params
