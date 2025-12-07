"""Negative tests for rate limiting/unauthorized access paths."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from unittest.mock import Mock

from services.api_command.deps import get_actor


@pytest.mark.asyncio
async def test_get_actor_with_invalid_scheme(monkeypatch):
    monkeypatch.setattr("services.api_command.deps.ALLOW_INSECURE_JWT", False)

    with pytest.raises(HTTPException) as exc:
        await get_actor(Mock(), authorization="Basic abcdef")

    assert exc.value.status_code == 401
    assert "Authorization header must be Bearer" in exc.value.detail


@pytest.mark.asyncio
async def test_get_actor_with_malformed_header(monkeypatch):
    monkeypatch.setattr("services.api_command.deps.ALLOW_INSECURE_JWT", False)

    with pytest.raises(HTTPException) as exc:
        await get_actor(Mock(), authorization="Bearer")

    assert exc.value.status_code == 401
    assert "Authorization header must be Bearer" in exc.value.detail
