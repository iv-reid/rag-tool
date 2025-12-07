"""Tests for ABAC authorization policies."""

from __future__ import annotations

import pytest

from libs.auth.policies import (
    AccountPolicy,
    DeliverablePolicy,
    InvoicePolicy,
    OpportunityPolicy,
    ProposalPolicy,
)


@pytest.mark.asyncio
async def test_account_policy_owner_update():
    policy = AccountPolicy()
    actor = {"user_id": "user-1", "role": "sales"}
    resource = {"owner_id": "user-1"}

    assert await policy.can_perform(actor, "update", resource) is True
    assert await policy.can_perform(actor, "delete", resource) is False


@pytest.mark.asyncio
async def test_account_policy_admin_delete():
    policy = AccountPolicy()
    actor = {"user_id": "admin", "role": "admin"}
    resource = {"owner_id": "user-1"}

    assert await policy.can_perform(actor, "delete", resource) is True


@pytest.mark.asyncio
async def test_opportunity_policy_account_scope():
    policy = OpportunityPolicy()
    actor = {"role": "sales", "account_id": "acct-1", "user_id": "user-1"}
    resource = {"account_id": "acct-1", "created_by": "user-2"}

    assert await policy.can_perform(actor, "read", resource) is True
    assert await policy.can_perform(actor, "update", resource) is True

    outsider = {"role": "sales", "account_id": "acct-2", "user_id": "user-3"}
    assert await policy.can_perform(outsider, "read", resource) is False


@pytest.mark.asyncio
async def test_proposal_policy_client_sign():
    policy = ProposalPolicy()
    actor = {"role": "client", "email": "client@example.com"}
    resource = {
        "shared_with": ["client@example.com"],
        "status": "shared",
        "drafted_by": "user-1",
        "account_id": "acct-1",
    }

    assert await policy.can_perform(actor, "sign", resource) is True

    not_shared = actor.copy()
    assert await policy.can_perform(not_shared, "share", resource) is False


@pytest.mark.asyncio
async def test_deliverable_policy_pm_submit_and_client_approve():
    policy = DeliverablePolicy()
    project_manager = {"role": "project_manager", "account_id": "acct-1"}
    client_actor = {"role": "client", "account_id": "acct-1"}
    resource = {
        "account_id": "acct-1",
        "client_id": "client-1",
        "status": "submitted",
        "reviewers": ["project_manager"],
        "allowed_roles": ["project_manager"],
    }

    assert await policy.can_perform(project_manager, "submit", resource) is True
    assert await policy.can_perform(client_actor, "approve", resource) is True


@pytest.mark.asyncio
async def test_invoice_policy_finance_record_payment():
    policy = InvoicePolicy()
    actor = {"role": "finance"}
    resource = {"status": "issued"}

    assert await policy.can_perform(actor, "record_payment", resource) is True

    viewer = {"role": "viewer"}
    assert await policy.can_perform(viewer, "record_payment", resource) is False
