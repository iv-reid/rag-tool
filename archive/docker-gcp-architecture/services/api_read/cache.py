"""Simple caching utilities for the Read API."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Protocol

from libs.auth.rbac import Actor


class CacheBackendProtocol(Protocol):
    """Protocol for cache backends used by the Read API."""

    async def get(self, key: str) -> Any: ...

    async def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None: ...


class NullCache(CacheBackendProtocol):
    """No-op cache backend used when caching is disabled."""

    async def get(self, key: str) -> Any:
        return None

    async def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        return None


@dataclass
class _CacheEntry:
    value: Any
    expires_at: datetime


class InMemoryCache(CacheBackendProtocol):
    """Process-local cache with TTL expiration."""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._store: dict[str, _CacheEntry] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Any:
        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None

            now = datetime.now(timezone.utc)
            if entry.expires_at <= now:
                self._store.pop(key, None)
                return None

            return entry.value

    async def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        ttl = ttl_seconds or self._ttl
        async with self._lock:
            self._store[key] = _CacheEntry(
                value=value,
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl),
            )


def build_cache_key(prefix: str, actor: Actor, **parts: Any) -> str:
    """Build a stable cache key based on actor and query parameters."""

    actor_fragment = "|".join(
        [
            f"user:{actor.user_id}",
            f"role:{actor.role}",
            f"account:{actor.account_id}",
            f"client:{actor.client_id}",
        ]
    )

    filters_fragment = "|".join(
        f"{key}:{parts[key]}"
        for key in sorted(parts.keys())
    )

    return f"{prefix}|{actor_fragment}|{filters_fragment}"


CacheBackend = CacheBackendProtocol

