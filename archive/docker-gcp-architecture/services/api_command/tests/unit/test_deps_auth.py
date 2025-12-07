"""Unit tests for JWT-based actor resolution dependency."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from unittest.mock import Mock

from libs.auth import create_access_token, create_refresh_token
from services.api_command.deps import get_actor


@pytest.mark.asyncio
async def test_get_actor_with_valid_token(monkeypatch):
    monkeypatch.setattr("services.api_command.deps.ALLOW_INSECURE_JWT", False)

    token = create_access_token(
        user_id="user-123",
        role="sales",
        account_id="acct-123",
        client_id="client-456",
        email="user@example.com",
    )

    actor = await get_actor(Mock(), authorization=f"Bearer {token}")

    assert actor.user_id == "user-123"
    assert actor.role == "sales"
    assert actor.account_id == "acct-123"
    assert actor.client_id == "client-456"
    assert actor.email == "user@example.com"


@pytest.mark.asyncio
async def test_get_actor_missing_authorization_raises(monkeypatch):
    monkeypatch.setattr("services.api_command.deps.ALLOW_INSECURE_JWT", False)

    with pytest.raises(HTTPException) as exc:
        await get_actor(Mock(), authorization=None)

    assert exc.value.status_code == 401
    assert "Authorization header missing" in exc.value.detail


@pytest.mark.asyncio
async def test_get_actor_rejects_refresh_token(monkeypatch):
    monkeypatch.setattr("services.api_command.deps.ALLOW_INSECURE_JWT", False)

    refresh_token = create_refresh_token(user_id="user-789", role="admin")

    with pytest.raises(HTTPException) as exc:
        await get_actor(Mock(), authorization=f"Bearer {refresh_token}")

    assert exc.value.status_code == 401
    assert "Invalid token type" in exc.value.detail
